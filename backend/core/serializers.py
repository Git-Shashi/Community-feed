"""
Serializers for the Community Feed API.

Design Principles:
- Keep serializers focused and readable
- Use SerializerMethodField sparingly (prefer annotations)
- Nested serializers for related data
"""

from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .models import User, Post, Comment


class UserSerializer(serializers.ModelSerializer):
    """Minimal user representation for nested use in posts/comments."""
    
    class Meta:
        model = User
        fields = ["id", "username"]


class UserDetailSerializer(serializers.ModelSerializer):
    """Full user details for profile/auth responses."""
    
    class Meta:
        model = User
        fields = ["id", "username", "email", "date_joined"]
        read_only_fields = ["id", "date_joined"]


class RegisterSerializer(serializers.ModelSerializer):
    """Serializer for user registration."""
    password = serializers.CharField(
        write_only=True, 
        required=True, 
        validators=[validate_password],
        style={"input_type": "password"}
    )
    password_confirm = serializers.CharField(
        write_only=True, 
        required=True,
        style={"input_type": "password"}
    )
    
    class Meta:
        model = User
        fields = ["username", "email", "password", "password_confirm"]
    
    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "Passwords don't match"})
        return attrs
    
    def create(self, validated_data):
        validated_data.pop("password_confirm")
        user = User.objects.create_user(
            username=validated_data["username"],
            email=validated_data.get("email", ""),
            password=validated_data["password"]
        )
        return user


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Custom JWT token serializer that includes user data in response."""
    
    def validate(self, attrs):
        data = super().validate(attrs)
        
        # Add user info to response
        data["user"] = {
            "id": self.user.id,
            "username": self.user.username,
            "email": self.user.email,
        }
        
        return data


class PostListSerializer(serializers.ModelSerializer):
    """
    Serializer for the post feed list view.
    
    Uses annotations from the view for:
    - comment_count (avoids N+1 with Count annotation)
    
    Uses denormalized field:
    - like_count (stored on Post model)
    
    Uses context for:
    - is_liked_by_user (requires 'liked_post_ids' in context)
    """
    author = UserSerializer(read_only=True)
    comment_count = serializers.IntegerField(read_only=True)
    is_liked_by_user = serializers.SerializerMethodField()
    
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
            "is_liked_by_user",
        ]
    
    def get_is_liked_by_user(self, obj):
        """Check if the current user has liked this post."""
        liked_post_ids = self.context.get("liked_post_ids", set())
        return obj.id in liked_post_ids


class PostCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating a new post."""
    
    class Meta:
        model = Post
        fields = ["title", "content"]


class CommentSerializer(serializers.ModelSerializer):
    """
    Flat serializer for individual comments.
    
    Used to serialize comments before tree construction.
    The 'children' field is added dynamically by build_comment_tree().
    
    Uses context for:
    - is_liked_by_user (requires 'liked_comment_ids' in context)
    """
    author = UserSerializer(read_only=True)
    parent_id = serializers.IntegerField(source="parent.id", allow_null=True, read_only=True)
    is_liked_by_user = serializers.SerializerMethodField()
    
    class Meta:
        model = Comment
        fields = [
            "id",
            "content",
            "author",
            "parent_id",
            "like_count",
            "created_at",
            "is_liked_by_user",
        ]
    
    def get_is_liked_by_user(self, obj):
        """Check if the current user has liked this comment."""
        liked_comment_ids = self.context.get("liked_comment_ids", set())
        return obj.id in liked_comment_ids


class CommentCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating a new comment."""
    parent_id = serializers.IntegerField(required=False, allow_null=True)
    
    class Meta:
        model = Comment
        fields = ["content", "parent_id"]
    
    def validate_parent_id(self, value):
        """Ensure parent comment exists and belongs to the same post."""
        if value is not None:
            post = self.context.get("post")
            try:
                parent = Comment.objects.get(pk=value)
                if parent.post_id != post.id:
                    raise serializers.ValidationError("Parent comment must belong to the same post")
            except Comment.DoesNotExist:
                raise serializers.ValidationError("Parent comment does not exist")
        return value


class PostDetailSerializer(serializers.ModelSerializer):
    """
    Serializer for post detail view with nested comments.
    
    The comments are passed as pre-built tree structure from the view.
    We use SerializerMethodField to include the tree as-is.
    """
    author = UserSerializer(read_only=True)
    comments = serializers.SerializerMethodField()
    comment_count = serializers.IntegerField(read_only=True)
    is_liked_by_user = serializers.SerializerMethodField()
    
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
            "is_liked_by_user",
        ]
    
    def get_comments(self, obj):
        """
        Returns the pre-built comment tree from context.
        
        The tree is built in the view using build_comment_tree() to avoid
        N+1 queries. We just pass it through here.
        """
        return self.context.get("comment_tree", [])
    
    def get_is_liked_by_user(self, obj):
        """Check if the current user has liked this post."""
        liked_post_ids = self.context.get("liked_post_ids", set())
        return obj.id in liked_post_ids
