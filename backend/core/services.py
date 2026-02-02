"""
Service layer for complex business logic.

Separating this from views keeps views thin and logic testable.
"""

from django.db import IntegrityError, transaction
from django.db.models import F

from .models import User, Post, Comment, PostLike, CommentLike, Event


# Karma values for different actions
KARMA_POST_LIKE = 5
KARMA_COMMENT_LIKE = 1


def build_comment_tree(flat_comments):
    """
    Build a nested comment tree from a flat list of comments.
    
    Algorithm:
    1. Index all comments by their ID in a dict
    2. Iterate once, attaching each comment to its parent's children list
    3. Return only root-level comments (parent_id=None)
    
    Time Complexity: O(n) where n = number of comments
    Space Complexity: O(n) for the lookup dict
    
    This avoids N+1 by:
    - Fetching ALL comments for a post in ONE query (done in view)
    - Building tree structure entirely in Python memory
    - No recursive DB queries per node
    
    Args:
        flat_comments: List of comment dicts with 'id', 'parent_id', and other fields
        
    Returns:
        List of root-level comment dicts, each with nested 'children' arrays
    """
    # Index by ID for O(1) lookup
    comment_map = {c["id"]: c for c in flat_comments}
    
    # Initialize children arrays
    for comment in flat_comments:
        comment["children"] = []
    
    # Build tree by attaching children to parents
    root_comments = []
    for comment in flat_comments:
        parent_id = comment.get("parent_id")
        if parent_id is None:
            # Root-level comment
            root_comments.append(comment)
        else:
            # Attach to parent's children
            parent = comment_map.get(parent_id)
            if parent:
                parent["children"].append(comment)
    
    return root_comments


def like_post(user, post):
    """
    Like a post atomically with karma tracking.
    
    Concurrency Protection:
    1. UniqueConstraint on (user, post) prevents double-likes at DB level
    2. transaction.atomic() ensures all-or-nothing operation
    3. F() expression for counter update avoids race conditions
    
    Why F() expression?
    - Without F(): read count -> increment in Python -> write back
      Race condition: two requests read same value, both write +1, lose one like
    - With F(): UPDATE posts SET like_count = like_count + 1
      Database handles atomicity, no race condition
    
    Args:
        user: The user performing the like
        post: The post to like
        
    Returns:
        tuple: (success: bool, already_liked: bool)
    """
    try:
        with transaction.atomic():
            # Create the like record (will fail if already exists due to UniqueConstraint)
            PostLike.objects.create(user=user, post=post)
            
            # Atomically increment counter using F() expression
            Post.objects.filter(pk=post.pk).update(like_count=F("like_count") + 1)
            
            # Create karma event for post author (only if not self-like)
            if user != post.author:
                Event.objects.create(
                    user=post.author,  # Who receives karma
                    actor=user,         # Who performed the action
                    event_type=Event.EventType.POST_LIKE,
                    karma=KARMA_POST_LIKE
                )
            
            return True, False  # success, not already liked
            
    except IntegrityError:
        # UniqueConstraint violation - user already liked this post
        return False, True  # not success, already liked


def unlike_post(user, post):
    """
    Unlike a post atomically and remove karma from leaderboard.
    
    Args:
        user: The user removing the like
        post: The post to unlike
        
    Returns:
        bool: True if unlike succeeded, False if wasn't liked
    """
    with transaction.atomic():
        deleted_count, _ = PostLike.objects.filter(user=user, post=post).delete()
        
        if deleted_count > 0:
            # Atomically decrement counter
            Post.objects.filter(pk=post.pk).update(like_count=F("like_count") - 1)
            
            # Delete the karma event (only if it wasn't a self-like)
            if user != post.author:
                Event.objects.filter(
                    user=post.author,
                    actor=user,
                    event_type=Event.EventType.POST_LIKE
                ).delete()
            
            return True
        
        return False  # Wasn't liked


def like_comment(user, comment):
    """
    Like a comment atomically with karma tracking.
    
    Same pattern as like_post but for comments.
    
    Args:
        user: The user performing the like
        comment: The comment to like
        
    Returns:
        tuple: (success: bool, already_liked: bool)
    """
    try:
        with transaction.atomic():
            # Create the like record
            CommentLike.objects.create(user=user, comment=comment)
            
            # Atomically increment counter
            Comment.objects.filter(pk=comment.pk).update(like_count=F("like_count") + 1)
            
            # Create karma event for comment author (only if not self-like)
            if user != comment.author:
                Event.objects.create(
                    user=comment.author,
                    actor=user,
                    event_type=Event.EventType.COMMENT_LIKE,
                    karma=KARMA_COMMENT_LIKE
                )
            
            return True, False
            
    except IntegrityError:
        return False, True


def unlike_comment(user, comment):
    """
    Unlike a comment atomically and remove karma from leaderboard.
    
    Args:
        user: The user removing the like
        comment: The comment to unlike
        
    Returns:
        bool: True if unlike succeeded, False if wasn't liked
    """
    with transaction.atomic():
        deleted_count, _ = CommentLike.objects.filter(user=user, comment=comment).delete()
        
        if deleted_count > 0:
            Comment.objects.filter(pk=comment.pk).update(like_count=F("like_count") - 1)
            
            # Delete the karma event (only if it wasn't a self-like)
            if user != comment.author:
                Event.objects.filter(
                    user=comment.author,
                    actor=user,
                    event_type=Event.EventType.COMMENT_LIKE
                ).delete()
            
            return True
        
        return False


def get_leaderboard(limit=5):
    """
    Get top users by karma earned in the last 24 hours.
    
    The Query Explained (line by line):
    
    ```python
    Event.objects                           # Start with Event table
        .filter(created_at__gte=cutoff)     # WHERE created_at >= now() - 24h
        .values("user")                     # GROUP BY user_id
        .annotate(karma_sum=Sum("karma"))   # SELECT SUM(karma) as karma_sum
        .order_by("-karma_sum")             # ORDER BY karma_sum DESC
        [:limit]                            # LIMIT 5
    ```
    
    SQL equivalent:
    ```sql
    SELECT user_id, SUM(karma) as karma_sum
    FROM events
    WHERE created_at >= NOW() - INTERVAL '24 hours'
    GROUP BY user_id
    ORDER BY karma_sum DESC
    LIMIT 5;
    ```
    
    Why this approach?
    1. No stored karma on User model - computed dynamically
    2. Time window is exact (24h rolling, not daily reset)
    3. Single query with proper indexing (event_time_user_idx)
    4. Scalable with millions of events (proper indexes)
    
    Args:
        limit: Number of top users to return (default 5)
        
    Returns:
        QuerySet of dicts: [{"user": id, "karma_sum": total, "username": str}, ...]
    """
    from datetime import timedelta
    from django.db.models import Sum
    from django.utils import timezone
    
    # Calculate 24h cutoff
    cutoff = timezone.now() - timedelta(hours=24)
    
    # The aggregation query
    leaderboard = (
        Event.objects
        .filter(created_at__gte=cutoff)        # Last 24 hours only
        .values("user")                         # Group by user_id
        .annotate(karma_sum=Sum("karma"))       # Sum karma per user
        .order_by("-karma_sum")                 # Highest first
        [:limit]                                # Top N only
    )
    
    # Fetch user details for display
    # This is 1 additional query, but necessary for usernames
    user_ids = [entry["user"] for entry in leaderboard]
    users = {u.id: u for u in User.objects.filter(id__in=user_ids)}
    
    # Combine user data with karma
    result = []
    for entry in leaderboard:
        user = users.get(entry["user"])
        if user:
            result.append({
                "user_id": user.id,
                "username": user.username,
                "karma": entry["karma_sum"]
            })
    
    return result

