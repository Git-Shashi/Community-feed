"""
API Views for Community Feed.

Design Principles:
- Views should be thin orchestrators
- Complex logic goes to services (when needed)
- Use select_related/prefetch_related to avoid N+1
- Annotate aggregates at queryset level
"""

from django.db.models import Count
from rest_framework import generics

from .models import Post
from .serializers import PostListSerializer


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
