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


class CommentSerializer(serializers.ModelSerializer):
    """
    Flat serializer for individual comments.
    
    Used to serialize comments before tree construction.
    The 'children' field is added dynamically by build_comment_tree().
    """
    author = UserSerializer(read_only=True)
    parent_id = serializers.IntegerField(source="parent.id", allow_null=True, read_only=True)
    
    class Meta:
        model = Comment
        fields = [
            "id",
            "content",
            "author",
            "parent_id",
            "like_count",
            "created_at",
        ]


class PostDetailSerializer(serializers.ModelSerializer):
    """
    Serializer for post detail view with nested comments.
    
    The comments are passed as pre-built tree structure from the view.
    We use SerializerMethodField to include the tree as-is.
    """
    author = UserSerializer(read_only=True)
    comments = serializers.SerializerMethodField()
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
            "comments",
        ]
    
    def get_comments(self, obj):
        """
        Returns the pre-built comment tree from context.
        
        The tree is built in the view using build_comment_tree() to avoid
        N+1 queries. We just pass it through here.
        """
        return self.context.get("comment_tree", [])
