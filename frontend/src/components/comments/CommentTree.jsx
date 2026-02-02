import { useState } from "react";
import { Link } from "react-router-dom";
import { Heart, Reply, Send, X, LogIn } from "lucide-react";
import { cn } from "../../lib/utils";
import { Button } from "../ui/Button";
import { likeComment, unlikeComment, createComment } from "../../services/api";
import { useAuth } from "../../context/AuthContext";

/**
 * Recursive comment component for rendering threaded comments.
 * 
 * The comments come pre-nested from the API (built in Python memory),
 * so we just recursively render the children array.
 */
export function Comment({ comment, depth = 0, postId, onCommentAdded }) {
  const [isLiked, setIsLiked] = useState(comment.is_liked_by_user || false);
  const [likeCount, setLikeCount] = useState(comment.like_count);
  const [isLoading, setIsLoading] = useState(false);
  const [showReplyForm, setShowReplyForm] = useState(false);
  const [replyContent, setReplyContent] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  
  const { isAuthenticated } = useAuth();

  const handleLike = async () => {
    if (isLoading || !isAuthenticated) return;
    
    setIsLoading(true);
    
    // Optimistic update
    const wasLiked = isLiked;
    const previousCount = likeCount;
    
    setIsLiked(!wasLiked);
    setLikeCount(wasLiked ? previousCount - 1 : previousCount + 1);
    
    try {
      if (wasLiked) {
        await unlikeComment(comment.id);
      } else {
        await likeComment(comment.id);
      }
    } catch (error) {
      // Revert on error
      setIsLiked(wasLiked);
      setLikeCount(previousCount);
      console.error("Failed to toggle comment like:", error);
    } finally {
      setIsLoading(false);
    }
  };

  const handleReply = async (e) => {
    e.preventDefault();
    if (!replyContent.trim() || isSubmitting || !isAuthenticated) return;
    
    setIsSubmitting(true);
    try {
      await createComment(postId, replyContent.trim(), comment.id);
      setReplyContent("");
      setShowReplyForm(false);
      onCommentAdded?.();
    } catch (error) {
      console.error("Failed to post reply:", error);
    } finally {
      setIsSubmitting(false);
    }
  };

  // Limit nesting depth visually (max 4 levels of indentation)
  const indentLevel = Math.min(depth, 4);

  return (
    <div
      className={cn(
        "border-l-2 border-gray-200 dark:border-gray-700",
        depth > 0 && "ml-4"
      )}
      style={{ marginLeft: indentLevel > 0 ? `${indentLevel * 16}px` : 0 }}
    >
      <div className="pl-4 py-3">
        <div className="flex items-center gap-2 text-sm text-gray-500 dark:text-gray-400 mb-1">
          <span className="font-medium text-gray-700 dark:text-gray-300">
            {comment.author.username}
          </span>
          <span>•</span>
          <time dateTime={comment.created_at}>
            {new Date(comment.created_at).toLocaleDateString()}
          </time>
        </div>
        <p className="text-gray-700 dark:text-gray-300 mb-2">
          {comment.content}
        </p>
        <div className="flex items-center gap-2">
          {isAuthenticated ? (
            <Button
              variant="ghost"
              size="sm"
              onClick={handleLike}
              disabled={isLoading}
              className={cn(
                "gap-1.5 -ml-2",
                isLiked && "text-red-500 hover:text-red-600"
              )}
            >
              <Heart className={cn("h-3.5 w-3.5", isLiked && "fill-current")} />
              <span className="text-xs">{likeCount}</span>
            </Button>
          ) : (
            <div className="flex items-center gap-1.5 text-gray-400 text-xs -ml-2 px-2">
              <Heart className="h-3.5 w-3.5" />
              <span>{likeCount}</span>
            </div>
          )}
          {isAuthenticated && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setShowReplyForm(!showReplyForm)}
              className="gap-1.5 text-gray-500 hover:text-gray-700 dark:hover:text-gray-300"
            >
              <Reply className="h-3.5 w-3.5" />
              <span className="text-xs">Reply</span>
            </Button>
          )}
        </div>
        
        {/* Reply form */}
        {showReplyForm && isAuthenticated && (
          <form onSubmit={handleReply} className="mt-3 flex gap-2">
            <input
              type="text"
              value={replyContent}
              onChange={(e) => setReplyContent(e.target.value)}
              placeholder="Write a reply..."
              className="flex-1 px-3 py-1.5 text-sm border border-gray-300 dark:border-gray-600 rounded-md 
                         bg-white dark:bg-gray-700 text-gray-900 dark:text-white
                         placeholder-gray-400 dark:placeholder-gray-500
                         focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              disabled={isSubmitting}
              autoFocus
            />
            <Button
              type="submit"
              size="sm"
              disabled={isSubmitting || !replyContent.trim()}
            >
              <Send className="h-3.5 w-3.5" />
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => {
                setShowReplyForm(false);
                setReplyContent("");
              }}
            >
              <X className="h-3.5 w-3.5" />
            </Button>
          </form>
        )}
      </div>
      
      {/* Render children recursively */}
      {comment.children && comment.children.length > 0 && (
        <div className="mt-1">
          {comment.children.map((child) => (
            <Comment 
              key={child.id} 
              comment={child} 
              depth={depth + 1} 
              postId={postId}
              onCommentAdded={onCommentAdded}
            />
          ))}
        </div>
      )}
    </div>
  );
}

/**
 * Container for the comment tree.
 * Receives pre-built nested structure from API.
 */
export function CommentTree({ comments, postId, onCommentAdded }) {
  if (!comments || comments.length === 0) {
    return (
      <p className="text-gray-500 dark:text-gray-400 text-center py-8">
        No comments yet. Be the first to comment!
      </p>
    );
  }

  return (
    <div className="space-y-2">
      {comments.map((comment) => (
        <Comment 
          key={comment.id} 
          comment={comment} 
          depth={0} 
          postId={postId}
          onCommentAdded={onCommentAdded}
        />
      ))}
    </div>
  );
}
