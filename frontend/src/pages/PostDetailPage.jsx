import { useState, useEffect } from "react";
import { useParams, Link } from "react-router-dom";
import { ArrowLeft, Heart, MessageCircle, Send, LogIn } from "lucide-react";
import { Button } from "../components/ui/Button";
import { Card, CardHeader, CardTitle, CardContent, CardFooter } from "../components/ui/Card";
import { CommentTree } from "../components/comments/CommentTree";
import { Leaderboard } from "../components/leaderboard/Leaderboard";
import { fetchPost, likePost, unlikePost, createComment } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { cn } from "../lib/utils";

export function PostDetailPage() {
  const { id } = useParams();
  const [post, setPost] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);
  const [isLiked, setIsLiked] = useState(false);
  const [likeCount, setLikeCount] = useState(0);
  const [isLiking, setIsLiking] = useState(false);
  const [newComment, setNewComment] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  
  const { isAuthenticated } = useAuth();

  const loadPost = async () => {
    try {
      const data = await fetchPost(id);
      setPost(data);
      setLikeCount(data.like_count);
      setError(null);
    } catch (err) {
      setError(err.message);
      console.error("Failed to fetch post:", err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadPost();
  }, [id]);

  const handleLike = async () => {
    if (isLiking || !isAuthenticated) return;
    
    setIsLiking(true);
    
    // Optimistic update
    const wasLiked = isLiked;
    const previousCount = likeCount;
    
    setIsLiked(!wasLiked);
    setLikeCount(wasLiked ? previousCount - 1 : previousCount + 1);
    
    try {
      if (wasLiked) {
        await unlikePost(id);
      } else {
        await likePost(id);
      }
    } catch (error) {
      // Revert on error
      setIsLiked(wasLiked);
      setLikeCount(previousCount);
      console.error("Failed to toggle like:", error);
    } finally {
      setIsLiking(false);
    }
  };

  if (isLoading) {
    return (
      <div className="max-w-6xl mx-auto px-4 py-8">
        <div className="text-center py-12 text-gray-500">Loading post...</div>
      </div>
    );
  }

  if (error || !post) {
    return (
      <div className="max-w-6xl mx-auto px-4 py-8">
        <div className="text-center py-12">
          <p className="text-red-500 mb-4">
            {error || "Post not found"}
          </p>
          <Link to="/" className="text-blue-600 hover:underline">
            Back to feed
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto px-4 py-8">
      <div className="flex gap-8">
        {/* Main content */}
        <div className="flex-1">
          <Link
            to="/"
            className="inline-flex items-center gap-1 text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-300 mb-4"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to feed
          </Link>
          
          <Card className="mb-6">
            <CardHeader>
              <div className="flex items-center gap-2 text-sm text-gray-500 dark:text-gray-400 mb-2">
                <span className="font-medium text-gray-700 dark:text-gray-300">
                  {post.author.username}
                </span>
                <span>•</span>
                <time dateTime={post.created_at}>
                  {new Date(post.created_at).toLocaleDateString()}
                </time>
              </div>
              <CardTitle className="text-2xl">{post.title}</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-gray-700 dark:text-gray-300 whitespace-pre-wrap">
                {post.content}
              </p>
            </CardContent>
            <CardFooter className="gap-4 border-t border-gray-100 dark:border-gray-700 pt-4">
              <Button
                variant="ghost"
                size="sm"
                onClick={handleLike}
                disabled={isLiking}
                className={cn(
                  "gap-1.5",
                  isLiked && "text-red-500 hover:text-red-600"
                )}
              >
                <Heart className={cn("h-4 w-4", isLiked && "fill-current")} />
                <span>{likeCount}</span>
              </Button>
              <div className="flex items-center gap-1.5 text-gray-500">
                <MessageCircle className="h-4 w-4" />
                <span>{post.comment_count} comments</span>
              </div>
            </CardFooter>
          </Card>
          
          {/* Comments section */}
          <div>
            <h2 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">
              Comments ({post.comment_count})
            </h2>
            
            {/* Top-level comment form */}
            {isAuthenticated ? (
              <form 
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (!newComment.trim() || isSubmitting) return;
                  
                  setIsSubmitting(true);
                  try {
                    const comment = await createComment(id, newComment.trim(), null);
                    // Reload post to get updated comments
                    await loadPost();
                    setNewComment("");
                  } catch (err) {
                    console.error("Failed to create comment:", err);
                    alert("Failed to post comment. Please try again.");
                  } finally {
                    setIsSubmitting(false);
                  }
                }}
                className="mb-6"
              >
                <div className="flex gap-2">
                  <textarea
                    value={newComment}
                    onChange={(e) => setNewComment(e.target.value)}
                    placeholder="Write a comment..."
                    rows={3}
                    className="flex-1 px-3 py-2 border border-gray-200 dark:border-gray-700 rounded-lg bg-white dark:bg-gray-800 text-gray-900 dark:text-white placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent resize-none"
                  />
                </div>
                <div className="flex justify-end mt-2">
                  <Button
                    type="submit"
                    disabled={!newComment.trim() || isSubmitting}
                    className="gap-1.5"
                  >
                    <Send className="h-4 w-4" />
                    {isSubmitting ? "Posting..." : "Post Comment"}
                  </Button>
                </div>
              </form>
            ) : (
              <Link
                to="/login"
                className="flex items-center justify-center gap-2 mb-6 p-4 bg-gray-100 dark:bg-gray-800 rounded-lg text-gray-600 dark:text-gray-400 hover:bg-gray-200 dark:hover:bg-gray-700 transition-colors"
              >
                <LogIn className="h-5 w-5" />
                <span>Login to comment</span>
              </Link>
            )}
            
            {post.comments && post.comments.length > 0 ? (
              <CommentTree 
                comments={post.comments} 
                postId={id}
                onCommentAdded={loadPost}
              />
            ) : (
              <p className="text-gray-500 dark:text-gray-400 text-center py-8">
                No comments yet. Be the first to comment!
              </p>
            )}
          </div>
        </div>
        
        {/* Sidebar */}
        <aside className="w-80 hidden lg:block">
          <div className="sticky top-8">
            <Leaderboard />
          </div>
        </aside>
      </div>
    </div>
  );
}
