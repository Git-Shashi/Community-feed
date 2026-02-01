"""
Service layer for complex business logic.

Separating this from views keeps views thin and logic testable.
"""

from collections import defaultdict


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
