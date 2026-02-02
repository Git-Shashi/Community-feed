"""
API Views for Community Feed.

Design Principles:
- Views should be thin orchestrators
- Complex logic goes to services (when needed)
- Use select_related/prefetch_related to avoid N+1
- Annotate aggregates at queryset level
"""

from django.db.models import Count
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import Post, Comment, User, PostLike, CommentLike
from .serializers import (
    PostListSerializer, 
    PostDetailSerializer, 
    PostCreateSerializer,
    CommentSerializer,
    CommentCreateSerializer,
    RegisterSerializer,
    UserDetailSerializer,
    CustomTokenObtainPairSerializer,
)
from .services import build_comment_tree, like_post, unlike_post, like_comment, unlike_comment


# ============================================================================
# AUTH VIEWS
# ============================================================================

class RegisterView(generics.CreateAPIView):
    """
    POST /api/auth/register/
    
    Register a new user account.
    Returns user data on success.
    """
    queryset = User.objects.all()
    permission_classes = [AllowAny]
    serializer_class = RegisterSerializer
    
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        
        return Response({
            "message": "User registered successfully",
            "user": UserDetailSerializer(user).data
        }, status=status.HTTP_201_CREATED)


class LoginView(TokenObtainPairView):
    """
    POST /api/auth/login/
    
    Login with username and password.
    Returns access token, refresh token, and user data.
    """
    permission_classes = [AllowAny]
    serializer_class = CustomTokenObtainPairSerializer


class CurrentUserView(APIView):
    """
    GET /api/auth/me/
    
    Get the current authenticated user's details.
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        return Response(UserDetailSerializer(request.user).data)


# ============================================================================
# POST VIEWS
# ============================================================================

class PostListCreateView(generics.ListCreateAPIView):
    """
    GET /api/posts/ - List all posts
    POST /api/posts/ - Create a new post (requires auth)
    
    Returns paginated list of posts with:
    - author (via select_related - single JOIN)
    - like_count (denormalized field on Post)
    - comment_count (via annotate - single COUNT subquery)
    - is_liked_by_user (if authenticated)
    
    Query Optimization:
    - select_related('author') avoids N+1 for author data
    - annotate(Count('comments')) adds comment count in same query
    - Total: 2 SQL queries (posts + user's likes) regardless of result count
    """
    permission_classes = [IsAuthenticatedOrReadOnly]
    
    def get_serializer_class(self):
        if self.request.method == "POST":
            return PostCreateSerializer
        return PostListSerializer
    
    def get_queryset(self):
        return (
            Post.objects
            .select_related("author")
            .annotate(comment_count=Count("comments"))
            .order_by("-created_at")
        )
    
    def get_serializer_context(self):
        """Add user's liked post IDs to serializer context."""
        context = super().get_serializer_context()
        if self.request.user.is_authenticated:
            liked_post_ids = set(
                PostLike.objects
                .filter(user=self.request.user)
                .values_list("post_id", flat=True)
            )
            context["liked_post_ids"] = liked_post_ids
        else:
            context["liked_post_ids"] = set()
        return context
    
    def perform_create(self, serializer):
        # Use authenticated user
        serializer.save(author=self.request.user)
    
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        
        # Return the full post data with author info
        post = Post.objects.select_related("author").annotate(
            comment_count=Count("comments")
        ).get(pk=serializer.instance.pk)
        
        return Response(
            PostListSerializer(post).data,
            status=status.HTTP_201_CREATED
        )


class PostDetailView(APIView):
    """
    GET /api/posts/{id}/
    
    Returns post with full nested comment tree.
    
    N+1 Prevention Strategy:
    1. Fetch post with author in 1 query (select_related)
    2. Fetch ALL comments for the post in 1 query (select_related for author)
    3. Build tree structure in Python memory using build_comment_tree()
    4. Fetch user's liked post/comment IDs (2 queries if authenticated)
    5. Total: 2-4 SQL queries regardless of comment count
    
    Why APIView instead of RetrieveAPIView?
    - We need custom logic to build comment tree
    - We pass tree through serializer context
    - More explicit control over the response
    """
    permission_classes = [AllowAny]
    
    def get(self, request, pk):
        # Query 1: Get post with author
        post = get_object_or_404(
            Post.objects
            .select_related("author")
            .annotate(comment_count=Count("comments")),
            pk=pk
        )
        
        # Query 2: Get ALL comments for this post with authors (flat list)
        comments = (
            Comment.objects
            .filter(post=post)
            .select_related("author")
            .order_by("created_at")
        )
        
        # Get user's liked IDs if authenticated
        liked_post_ids = set()
        liked_comment_ids = set()
        if request.user.is_authenticated:
            # Query 3: Get user's liked post IDs
            if PostLike.objects.filter(user=request.user, post=post).exists():
                liked_post_ids.add(post.id)
            
            # Query 4: Get user's liked comment IDs for this post
            comment_ids = [c.id for c in comments]
            liked_comment_ids = set(
                CommentLike.objects
                .filter(user=request.user, comment_id__in=comment_ids)
                .values_list("comment_id", flat=True)
            )
        
        # Serialize flat comments with liked context
        flat_comments = CommentSerializer(
            comments, 
            many=True,
            context={"liked_comment_ids": liked_comment_ids}
        ).data
        
        # Build tree in memory (O(n) time, O(n) space)
        comment_tree = build_comment_tree(flat_comments)
        
        # Serialize post with tree in context
        serializer = PostDetailSerializer(
            post,
            context={
                "comment_tree": comment_tree,
                "liked_post_ids": liked_post_ids,
            }
        )
        
        return Response(serializer.data)


class CommentCreateView(APIView):
    """
    POST /api/posts/{post_id}/comments/
    
    Create a new comment on a post. Supports nested replies via parent_id.
    Requires authentication.
    
    Request body:
    {
        "content": "Comment text",
        "parent_id": null  // or comment ID for replies
    }
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request, post_id):
        post = get_object_or_404(Post, pk=post_id)
        
        serializer = CommentCreateSerializer(
            data=request.data,
            context={"post": post}
        )
        serializer.is_valid(raise_exception=True)
        
        # Get parent if provided
        parent_id = serializer.validated_data.get("parent_id")
        parent = None
        if parent_id:
            parent = Comment.objects.get(pk=parent_id)
        
        # Create the comment with authenticated user
        comment = Comment.objects.create(
            post=post,
            author=request.user,
            parent=parent,
            content=serializer.validated_data["content"]
        )
        
        # Return the created comment
        return Response(
            CommentSerializer(comment).data,
            status=status.HTTP_201_CREATED
        )


class PostLikeView(APIView):
    """
    POST /api/posts/{id}/like/
    DELETE /api/posts/{id}/like/
    
    Like or unlike a post. Requires authentication.
    
    Concurrency Guarantees:
    - UniqueConstraint prevents double-likes at DB level
    - transaction.atomic() ensures all-or-nothing
    - F() expression for counter avoids race conditions
    - Event created for karma tracking
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request, pk):
        post = get_object_or_404(Post.objects.select_related("author"), pk=pk)
        
        success, already_liked = like_post(request.user, post)
        
        if already_liked:
            return Response(
                {"error": "You have already liked this post"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Refresh to get updated like_count
        post.refresh_from_db()
        
        return Response({
            "message": "Post liked successfully",
            "like_count": post.like_count
        }, status=status.HTTP_201_CREATED)
    
    def delete(self, request, pk):
        post = get_object_or_404(Post, pk=pk)
        
        success = unlike_post(request.user, post)
        
        if not success:
            return Response(
                {"error": "You haven't liked this post"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        post.refresh_from_db()
        
        return Response({
            "message": "Post unliked successfully",
            "like_count": post.like_count
        })


class CommentLikeView(APIView):
    """
    POST /api/comments/{id}/like/
    DELETE /api/comments/{id}/like/
    
    Like or unlike a comment. Requires authentication.
    Same concurrency guarantees as PostLikeView.
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request, pk):
        comment = get_object_or_404(Comment.objects.select_related("author"), pk=pk)
        
        success, already_liked = like_comment(request.user, comment)
        
        if already_liked:
            return Response(
                {"error": "You have already liked this comment"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        comment.refresh_from_db()
        
        return Response({
            "message": "Comment liked successfully",
            "like_count": comment.like_count
        }, status=status.HTTP_201_CREATED)
    
    def delete(self, request, pk):
        comment = get_object_or_404(Comment, pk=pk)
        
        success = unlike_comment(request.user, comment)
        
        if not success:
            return Response(
                {"error": "You haven't liked this comment"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        comment.refresh_from_db()
        
        return Response({
            "message": "Comment unliked successfully",
            "like_count": comment.like_count
        })


class LeaderboardView(APIView):
    """
    GET /api/leaderboard/
    
    Returns top 5 users by karma earned in the last 24 hours.
    
    Query Explanation:
    1. Filter events from last 24 hours
    2. Group by user_id
    3. Sum karma per user
    4. Order by karma descending
    5. Take top 5
    
    See services.get_leaderboard() for detailed query breakdown.
    
    Response:
    {
        "leaderboard": [
            {"user_id": 1, "username": "alice", "karma": 25},
            {"user_id": 2, "username": "bob", "karma": 18},
            ...
        ]
    }
    """
    
    def get(self, request):
        from .services import get_leaderboard
        
        leaderboard = get_leaderboard(limit=5)
        
        return Response({
            "leaderboard": leaderboard
        })
