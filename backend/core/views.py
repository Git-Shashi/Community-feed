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
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Post, Comment, User
from .serializers import PostListSerializer, PostDetailSerializer, CommentSerializer
from .services import build_comment_tree, like_post, unlike_post, like_comment, unlike_comment


class PostListView(generics.ListAPIView):
    """
    GET /api/posts/
    
    Returns paginated list of posts with:
    - author (via select_related - single JOIN)
    - like_count (denormalized field on Post)
    - comment_count (via annotate - single COUNT subquery)
    
    Query Optimization:
    - select_related('author') avoids N+1 for author data
    - annotate(Count('comments')) adds comment count in same query
    - Total: 1 SQL query regardless of result count
    """
    serializer_class = PostListSerializer
    
    def get_queryset(self):
        return (
            Post.objects
            .select_related("author")
            .annotate(comment_count=Count("comments"))
            .order_by("-created_at")
        )


class PostDetailView(APIView):
    """
    GET /api/posts/{id}/
    
    Returns post with full nested comment tree.
    
    N+1 Prevention Strategy:
    1. Fetch post with author in 1 query (select_related)
    2. Fetch ALL comments for the post in 1 query (select_related for author)
    3. Build tree structure in Python memory using build_comment_tree()
    4. Total: 2 SQL queries regardless of comment count
    
    Why APIView instead of RetrieveAPIView?
    - We need custom logic to build comment tree
    - We pass tree through serializer context
    - More explicit control over the response
    """
    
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
        
        # Serialize flat comments
        flat_comments = CommentSerializer(comments, many=True).data
        
        # Build tree in memory (O(n) time, O(n) space)
        comment_tree = build_comment_tree(flat_comments)
        
        # Serialize post with tree in context
        serializer = PostDetailSerializer(
            post,
            context={"comment_tree": comment_tree}
        )
        
        return Response(serializer.data)


class PostLikeView(APIView):
    """
    POST /api/posts/{id}/like/
    DELETE /api/posts/{id}/like/
    
    Like or unlike a post.
    
    Concurrency Guarantees:
    - UniqueConstraint prevents double-likes at DB level
    - transaction.atomic() ensures all-or-nothing
    - F() expression for counter avoids race conditions
    - Event created for karma tracking
    
    Note: For demo purposes, we use a query param ?user_id=X
    In production, this would use request.user from authentication
    """
    
    def post(self, request, pk):
        post = get_object_or_404(Post.objects.select_related("author"), pk=pk)
        
        # Demo: get user from query param (production would use request.user)
        user_id = request.query_params.get("user_id")
        if not user_id:
            return Response(
                {"error": "user_id query param required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user = get_object_or_404(User, pk=user_id)
        
        success, already_liked = like_post(user, post)
        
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
        
        user_id = request.query_params.get("user_id")
        if not user_id:
            return Response(
                {"error": "user_id query param required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user = get_object_or_404(User, pk=user_id)
        
        success = unlike_post(user, post)
        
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
    
    Like or unlike a comment.
    Same concurrency guarantees as PostLikeView.
    """
    
    def post(self, request, pk):
        comment = get_object_or_404(Comment.objects.select_related("author"), pk=pk)
        
        user_id = request.query_params.get("user_id")
        if not user_id:
            return Response(
                {"error": "user_id query param required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user = get_object_or_404(User, pk=user_id)
        
        success, already_liked = like_comment(user, comment)
        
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
        
        user_id = request.query_params.get("user_id")
        if not user_id:
            return Response(
                {"error": "user_id query param required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user = get_object_or_404(User, pk=user_id)
        
        success = unlike_comment(user, comment)
        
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
