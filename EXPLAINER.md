

````md
# Community Feed – Technical Explainer

This document explains the key technical decisions behind the Community Feed system, with a focus on performance, correctness under concurrency, and real-world scalability.

---

## 1. The Tree: Nested Comments (Avoiding N+1 Queries)

### Database Model

Comments are modeled using the **Adjacency List** pattern with a self-referential foreign key.

```python
class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE)
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="children"
    )
    content = models.TextField()
    like_count = models.PositiveIntegerField(default=0)
````

* `parent = NULL` → top-level comment
* `parent != NULL` → reply to another comment

This schema supports arbitrary nesting while remaining simple and index-friendly.

---

### The N+1 Problem

A naïve recursive approach causes one query per comment node:

```python
# ❌ BAD: N+1 queries
def get_children(comment):
    children = Comment.objects.filter(parent=comment)
    return [
        {"comment": c, "children": get_children(c)}
        for c in children
    ]
```

With 50 nested comments, this can trigger 50+ database queries.

---

### Optimized Strategy (Used)

We fetch **all comments for a post in a single query** and construct the tree **in memory**.

```python
# Query 1: Fetch the post
post = Post.objects.select_related("author").get(pk=pk)

# Query 2: Fetch ALL comments for the post (flat)
comments = (
    Comment.objects
    .filter(post=post)
    .select_related("author")
    .values("id", "parent_id", "content", "like_count", "author__username")
)
```

Tree construction is done in O(n) time:

```python
def build_comment_tree(flat_comments):
    comment_map = {c["id"]: c for c in flat_comments}
    
    for comment in flat_comments:
        comment["children"] = []

    roots = []
    for comment in flat_comments:
        parent_id = comment["parent_id"]
        if parent_id is None:
            roots.append(comment)
        else:
            comment_map[parent_id]["children"].append(comment)

    return roots
```

### Result

* **Constant query count (2 queries)** regardless of nesting depth
* No recursive database access
* Fully deterministic performance

---

## 2. The Math: 24-Hour Leaderboard Aggregation

### Requirement

The leaderboard must show the **Top 5 users by karma earned in the last 24 hours only**.
Derived state (like `daily_karma`) must not be stored on the User model.

---

### Event-Based Design

Each karma-granting action is stored as an immutable event.

```text
Event
- user        (who receives karma)
- actor       (who performed the action)
- event_type  (POST_LIKE / COMMENT_LIKE)
- karma
- created_at
```

This enables:

* rolling time-window queries
* auditability
* future extensibility

---

### Django ORM Query

```python
from datetime import timedelta
from django.db.models import Sum
from django.utils import timezone

cutoff = timezone.now() - timedelta(hours=24)

leaderboard = (
    Event.objects
    .filter(created_at__gte=cutoff)
    .values("user")
    .annotate(karma_sum=Sum("karma"))
    .order_by("-karma_sum")[:5]
)
```

---

### Generated SQL

```sql
SELECT user_id, SUM(karma) AS karma_sum
FROM events
WHERE created_at >= NOW() - INTERVAL '24 hours'
GROUP BY user_id
ORDER BY karma_sum DESC
LIMIT 5;
```

### Why This Works

* Time-window filtering is handled by the database
* Aggregation is performed on indexed columns
* No redundant state stored on User

---

## 3. The AI Audit: Concurrency Bug in Like Logic

### AI-Generated Code (Buggy)

```python
# ❌ BUGGY: Race condition
def like_post(user, post):
    if PostLike.objects.filter(user=user, post=post).exists():
        return False, True

    PostLike.objects.create(user=user, post=post)

    post.like_count += 1
    post.save()

    return True, False
```

---

### Why This Fails

Under concurrent requests:

1. Two requests pass the `exists()` check
2. Both attempt to create a like
3. Both read `like_count = 10`
4. Both write `like_count = 11` → **lost update**

Even with a unique constraint, the counter update is unsafe.

---

### Correct, Production-Safe Implementation

```python
from django.db import transaction
from django.db.models import F
from django.db.utils import IntegrityError

def like_post(user, post):
    try:
        with transaction.atomic():
            PostLike.objects.create(user=user, post=post)

            Post.objects.filter(pk=post.pk).update(
                like_count=F("like_count") + 1
            )

            Event.objects.create(
                user=post.author,
                actor=user,
                event_type=Event.EventType.POST_LIKE,
                karma=5,
            )

            return True, False

    except IntegrityError:
        # UniqueConstraint caught double-like
        return False, True
```

---

### What Changed

1. **UniqueConstraint** enforces correctness at the database level
2. **F() expressions** prevent lost updates
3. **transaction.atomic()** guarantees all-or-nothing behavior

---

### Lesson Learned

AI tools often generate code that works on the “happy path” but fails under real concurrency.
Every write operation must be evaluated under the question:

Also AI failed and did not suggested me that that red on like button . once the user have liked it it should be red whenever the user logins from the any system and revisits the post or comment it should display the red like button. I debugged it and added is liked feature.

> *What happens if two requests arrive at the same time?*

---

## Summary

* Nested comments are fetched in constant queries and built in memory
* Leaderboard uses event-based aggregation over a rolling 24-hour window
* Like operations are fully concurrency-safe and database-enforced

This design prioritizes correctness, performance, and long-term maintainability.

```

