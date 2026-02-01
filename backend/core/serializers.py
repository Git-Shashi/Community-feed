"""
Serializers for the Community Feed API.

Design Principles:
- Keep serializers focused and readable
- Use SerializerMethodField sparingly (prefer annotations)
- Nested serializers for related data
"""

from rest_framework import serializers
from .models import User, Post, Comment


class UserSerializer(serializers.ModelSerializer):
    """Minimal user representation for nested use in posts/comments."""
    
    class Meta:
        model = User
        fields = ["id", "username"]


class PostListSerializer(serializers.ModelSerializer):
    """
    Serializer for the post feed list view.
    
    Uses annotations from the view for:
    - comment_count (avoids N+1 with Count annotation)
    
    Uses denormalized field:
    - like_count (stored on Post model)
    """
    author = UserSerializer(read_only=True)
    comment_count = serializers.IntegerField(read_only=True)
    
    class Meta:
        model = Post
        fields = [
            "id",
            "title",
            "content",
            "author",
            "like_count",
            "comment_count",
            "created_at",
        ]
