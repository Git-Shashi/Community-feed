import { useState } from "react";
import { Heart, MessageCircle } from "lucide-react";
import { Link } from "react-router-dom";
import { cn } from "../../lib/utils";
import { Button } from "../ui/Button";
import { Card, CardHeader, CardTitle, CardContent, CardFooter } from "../ui/Card";
import { likePost, unlikePost } from "../../services/api";
import { useAuth } from "../../context/AuthContext";

export function PostCard({ post, onLikeChange }) {
  const [isLiked, setIsLiked] = useState(post.is_liked_by_user || false);
  const [likeCount, setLikeCount] = useState(post.like_count);
  const [isLoading, setIsLoading] = useState(false);
  
  const { isAuthenticated } = useAuth();

  const handleLike = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    
    if (isLoading || !isAuthenticated) return;
    
    setIsLoading(true);
    
    // Optimistic update
    const wasLiked = isLiked;
    const previousCount = likeCount;
    
    setIsLiked(!wasLiked);
    setLikeCount(wasLiked ? previousCount - 1 : previousCount + 1);
    
    try {
      if (wasLiked) {
        await unlikePost(post.id);
      } else {
        await likePost(post.id);
      }
      onLikeChange?.();
    } catch (error) {
      // Revert on error
      setIsLiked(wasLiked);
      setLikeCount(previousCount);
      console.error("Failed to toggle like:", error);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <Card className="hover:shadow-md transition-shadow">
      <Link to={`/posts/${post.id}`}>
        <CardHeader>
          <div className="flex items-center gap-2 text-sm text-gray-500 dark:text-gray-400 mb-1">
            <span className="font-medium text-gray-700 dark:text-gray-300">
              {post.author.username}
            </span>
            <span>•</span>
            <time dateTime={post.created_at}>
              {new Date(post.created_at).toLocaleDateString()}
            </time>
          </div>
          <CardTitle className="text-xl hover:text-blue-600 dark:hover:text-blue-400 transition-colors">
            {post.title}
          </CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-gray-600 dark:text-gray-300 line-clamp-3">
            {post.content}
          </p>
        </CardContent>
      </Link>
      <CardFooter className="gap-4 border-t border-gray-100 dark:border-gray-700 pt-3">
        {isAuthenticated ? (
          <Button
            variant="ghost"
            size="sm"
            onClick={handleLike}
            disabled={isLoading}
            className={cn(
              "gap-1.5",
              isLiked && "text-red-500 hover:text-red-600"
            )}
          >
            <Heart
              className={cn("h-4 w-4", isLiked && "fill-current")}
            />
            <span>{likeCount}</span>
          </Button>
        ) : (
          <div className="flex items-center gap-1.5 px-3 py-1.5 text-gray-400 text-sm">
            <Heart className="h-4 w-4" />
            <span>{likeCount}</span>
          </div>
        )}
        <Link to={`/posts/${post.id}`}>
          <Button variant="ghost" size="sm" className="gap-1.5">
            <MessageCircle className="h-4 w-4" />
            <span>{post.comment_count}</span>
          </Button>
        </Link>
      </CardFooter>
    </Card>
  );
}
