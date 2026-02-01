"""
Core models for Community Feed.

Design Decisions:
- User extends AbstractUser for future extensibility (avatar, bio, etc.)
- Like counts are denormalized on Post/Comment to avoid COUNT(*) on every request
- PostLike/CommentLike use DB-level UniqueConstraint to prevent double-likes
- Event table tracks karma for time-windowed aggregation (24h leaderboard)
"""

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """
    Custom user model extending Django's AbstractUser.
    
    Why extend? We may need to add fields like avatar, bio later.
    Starting with AbstractUser makes this trivial without migrations headaches.
    """
    
    class Meta:
        db_table = "users"


class Post(models.Model):
    """
    A post in the community feed.
    
    like_count is denormalized to avoid expensive COUNT(*) aggregations
    on every feed request. Updated atomically using F() expressions.
    """
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="posts"
    )
    title = models.CharField(max_length=255)
    content = models.TextField()
    like_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "posts"
        ordering = ["-created_at"]
        indexes = [
            # For feed ordering (newest first)
            models.Index(fields=["-created_at"], name="post_created_at_idx"),
            # For "my posts" queries
            models.Index(fields=["author"], name="post_author_idx"),
        ]

    def __str__(self):
        return self.title


class Comment(models.Model):
    """
    A comment on a post. Supports threading via self-referential parent FK.
    
    Tree Structure:
    - parent=NULL → top-level comment
    - parent=<id> → reply to that comment
    
    N+1 Prevention Strategy:
    - Fetch ALL comments for a post in ONE query
    - Build tree structure in Python memory
    - No recursive DB queries per node
    """
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="comments"
    )
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="comments"
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="children"
    )
    content = models.TextField()
    like_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "comments"
        ordering = ["created_at"]
        indexes = [
            # Critical: fetch all comments for a post in ONE query
            models.Index(fields=["post"], name="comment_post_idx"),
            # Composite for efficient ordered retrieval per post
            models.Index(fields=["post", "created_at"], name="comment_post_time_idx"),
        ]

    def __str__(self):
        return f"Comment by {self.author.username} on {self.post.title}"


class PostLike(models.Model):
    """
    Junction table for User ↔ Post likes.
    
    Concurrency Protection:
    - UniqueConstraint at DB level prevents double-likes
    - Even with race conditions, second INSERT will fail
    - Application code catches IntegrityError and handles gracefully
    """
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="post_likes"
    )
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="likes"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "post_likes"
        constraints = [
            # DB-level enforcement: user can only like a post once
            models.UniqueConstraint(
                fields=["user", "post"],
                name="unique_post_like"
            )
        ]

    def __str__(self):
        return f"{self.user.username} liked {self.post.title}"


class CommentLike(models.Model):
    """
    Junction table for User ↔ Comment likes.
    Same pattern as PostLike for consistency and double-like prevention.
    """
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="comment_likes"
    )
    comment = models.ForeignKey(
        Comment,
        on_delete=models.CASCADE,
        related_name="likes"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "comment_likes"
        constraints = [
            # DB-level enforcement: user can only like a comment once
            models.UniqueConstraint(
                fields=["user", "comment"],
                name="unique_comment_like"
            )
        ]

    def __str__(self):
        return f"{self.user.username} liked comment #{self.comment.id}"


class Event(models.Model):
    """
    Immutable log of karma-granting actions.
    
    Why this exists (instead of storing karma on User):
    1. User.karma would require complex delta tracking or full recalculation
    2. Event log enables time-windowed queries (last 24h for leaderboard)
    3. Immutable append-only log is auditable and debuggable
    4. Simple aggregation: SUM(karma) WHERE created_at >= 24h ago GROUP BY user
    
    Karma Values:
    - POST_LIKE: +5 (creating valuable content is rewarded more)
    - COMMENT_LIKE: +1 (engagement is rewarded but less than content)
    """
    
    class EventType(models.TextChoices):
        POST_LIKE = "POST_LIKE", "Post Like"
        COMMENT_LIKE = "COMMENT_LIKE", "Comment Like"
    
    # Who receives the karma (post/comment author)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="karma_events"
    )
    # Who performed the action (the liker)
    actor = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="actions"
    )
    event_type = models.CharField(
        max_length=20,
        choices=EventType.choices
    )
    karma = models.PositiveSmallIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "events"
        indexes = [
            # Critical for leaderboard: WHERE created_at >= now() - 24h
            models.Index(fields=["-created_at"], name="event_created_at_idx"),
            # For per-user karma queries
            models.Index(fields=["user"], name="event_user_idx"),
            # Composite: optimal for leaderboard aggregation query
            models.Index(
                fields=["created_at", "user"],
                name="event_time_user_idx"
            ),
        ]

    def __str__(self):
        return f"{self.event_type}: {self.actor.username} → {self.user.username} (+{self.karma})"
