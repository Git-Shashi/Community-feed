# Community Feed - Technical Explainer

This document explains the key architectural decisions, query optimizations, and lessons learned during development.

---

## 1️⃣ The Tree: Nested Comments Without N+1

### How Comments Are Modeled

Comments use the **Adjacency List** pattern with a self-referential foreign key:

```python
class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE)
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE)
    content = models.TextField()
    like_count = models.PositiveIntegerField(default=0)
```

- `parent=NULL` → top-level comment
- `parent=<id>` → reply to that comment

### How the Tree Is Built

**The Problem:** Naive recursive fetching would cause N+1 queries:
```python
# ❌ BAD: N+1 queries (DON'T DO THIS)
def get_children(comment):
    children = Comment.objects.filter(parent=comment)  # Query per node!
    return [{"comment": c, "children": get_children(c)} for c in children]
```

**The Solution:** Fetch flat, build tree in memory:

```python
# ✅ GOOD: 2 queries total (DO THIS)

# Query 1: Get post
post = Post.objects.select_related("author").get(pk=pk)

# Query 2: Get ALL comments for this post (flat list)
comments = Comment.objects.filter(post=post).select_related("author")

# Build tree in Python memory (O(n) time)
def build_comment_tree(flat_comments):
    comment_map = {c["id"]: c for c in flat_comments}
    
    for comment in flat_comments:
        comment["children"] = []
    
    root_comments = []
    for comment in flat_comments:
        parent_id = comment.get("parent_id")
        if parent_id is None:
            root_comments.append(comment)
        else:
            parent = comment_map.get(parent_id)
            if parent:
                parent["children"].append(comment)
    
    return root_comments
```

### Why This Avoids N+1

| Approach | Query Count (50 comments) | Query Count (1000 comments) |
|----------|---------------------------|------------------------------|
| Recursive fetch | 50+ queries | 1000+ queries |
| **In-memory tree** | **2 queries** | **2 queries** |

The algorithm:
1. Index all comments by ID in a dictionary: O(n)
2. Single pass to attach children to parents: O(n)
3. Return only root-level comments

**Total: O(n) time, O(n) space, constant query count.**

---

## 2️⃣ The Math: Leaderboard Query Explained

### The Django ORM Query

```python
from datetime import timedelta
from django.db.models import Sum
from django.utils import timezone

cutoff = timezone.now() - timedelta(hours=24)

leaderboard = (
    Event.objects
    .filter(created_at__gte=cutoff)        # Line 1
    .values("user")                         # Line 2
    .annotate(karma_sum=Sum("karma"))       # Line 3
    .order_by("-karma_sum")                 # Line 4
    [:5]                                    # Line 5
)
```

### Line-by-Line Explanation

| Line | Django ORM | SQL Equivalent | Purpose |
|------|------------|----------------|---------|
| 1 | `.filter(created_at__gte=cutoff)` | `WHERE created_at >= '2026-01-31 15:00:00'` | Only events from last 24 hours |
| 2 | `.values("user")` | `GROUP BY user_id` | Group events by karma recipient |
| 3 | `.annotate(karma_sum=Sum("karma"))` | `SELECT SUM(karma) as karma_sum` | Sum karma per user |
| 4 | `.order_by("-karma_sum")` | `ORDER BY karma_sum DESC` | Highest karma first |
| 5 | `[:5]` | `LIMIT 5` | Top 5 only |

### Generated SQL

```sql
SELECT user_id, SUM(karma) as karma_sum
FROM events
WHERE created_at >= NOW() - INTERVAL '24 hours'
GROUP BY user_id
ORDER BY karma_sum DESC
LIMIT 5;
```

### Why Event Table Instead of User.karma?

| Approach | Pros | Cons |
|----------|------|------|
| `User.karma` field | Fast reads | Requires recalculation for time windows, complex to maintain |
| **Event table** | Exact 24h window, auditable, immutable log | Aggregation on read (mitigated by indexes) |

The Event table enables:
- Rolling 24-hour windows (not daily reset)
- Historical analysis
- Easy debugging ("why does user X have this karma?")

### Indexes Used

```python
class Meta:
    indexes = [
        models.Index(fields=["-created_at"], name="event_created_at_idx"),
        models.Index(fields=["created_at", "user"], name="event_time_user_idx"),
    ]
```

The composite index `(created_at, user)` is optimal for this query pattern.

---

## 3️⃣ The AI Audit: What Went Wrong and How I Fixed It

### The Bug: Race Condition in Like Counter

**AI-Generated Code (Buggy):**

```python
# ❌ BUGGY: Race condition
def like_post(user, post):
    if PostLike.objects.filter(user=user, post=post).exists():
        return False, True  # Already liked
    
    PostLike.objects.create(user=user, post=post)
    
    # Race condition here!
    post.like_count += 1
    post.save()
    
    return True, False
```

**Why It Failed:**

Two concurrent requests could both:
1. Pass the `exists()` check (both see no like exists)
2. Both create a PostLike (one would fail if UniqueConstraint exists)
3. Both increment `like_count` with stale values

Scenario:
- Request A reads `like_count = 10`
- Request B reads `like_count = 10`
- Request A writes `like_count = 11`
- Request B writes `like_count = 11` (lost update!)

**The Fix: F() Expressions + transaction.atomic()**

```python
# ✅ FIXED: Atomic operations
def like_post(user, post):
    try:
        with transaction.atomic():
            # Create will fail if UniqueConstraint violated
            PostLike.objects.create(user=user, post=post)
            
            # F() expression: UPDATE SET like_count = like_count + 1
            # Database handles atomicity, no race condition
            Post.objects.filter(pk=post.pk).update(
                like_count=F("like_count") + 1
            )
            
            # Event creation inside transaction
            Event.objects.create(
                user=post.author,
                actor=user,
                event_type=Event.EventType.POST_LIKE,
                karma=KARMA_POST_LIKE
            )
            
            return True, False
            
    except IntegrityError:
        # UniqueConstraint caught the double-like
        return False, True
```

**Why This Works:**

1. `UniqueConstraint` at DB level prevents double-likes even with race conditions
2. `F("like_count") + 1` generates `UPDATE ... SET like_count = like_count + 1` which is atomic
3. `transaction.atomic()` ensures all-or-nothing (like + counter + event)

### Lesson Learned

AI assistants often generate "happy path" code that works in sequential testing but fails under concurrency. Always ask:
- What if two requests arrive simultaneously?
- What if the database sees interleaved operations?
- Where are the critical sections?

---

## 📊 Summary of Optimizations

| Feature | Naive Approach | Our Approach | Improvement |
|---------|----------------|--------------|-------------|
| Nested comments | N+1 recursive queries | In-memory tree build | O(n) queries → O(1) |
| Like counts | COUNT(*) on every request | Denormalized counter + F() | Aggregation → Read |
| Double-like prevention | Application-level check | DB UniqueConstraint | Race-safe |
| Leaderboard | Store karma on User | Event log + aggregation | Flexible time windows |

---

## 🏗️ Architecture Decisions

1. **Thin Views, Fat Services**: Complex business logic lives in `services.py`, views just orchestrate.

2. **Denormalization with Discipline**: `like_count` on Post/Comment avoids aggregation but requires atomic updates.

3. **Immutable Event Log**: Events are append-only, enabling historical analysis and time-windowed queries.

4. **Optimistic UI**: Frontend updates immediately, reverts on error. Better UX than waiting for server.

---

## 🧪 Testing Recommendations

For production, add tests for:

1. **Concurrency**: Use `threading` or `pytest-django` with `--parallel` to test race conditions
2. **Comment tree edge cases**: Orphaned children, deep nesting, circular references (shouldn't happen but...)
3. **Leaderboard boundary**: Events exactly 24h ago, timezone handling
4. **Like/unlike cycles**: Rapid toggling shouldn't corrupt counters
