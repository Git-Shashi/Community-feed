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
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Post, Comment
from .serializers import PostListSerializer, PostDetailSerializer, CommentSerializer
from .services import build_comment_tree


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

