import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { PenSquare, X, LogIn } from "lucide-react";
import { PostCard } from "../components/posts/PostCard";
import { CreatePostForm } from "../components/posts/CreatePostForm";
import { Leaderboard } from "../components/leaderboard/Leaderboard";
import { fetchPosts } from "../services/api";
import { useAuth } from "../context/AuthContext";

export function FeedPage() {
  const [posts, setPosts] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showCreateForm, setShowCreateForm] = useState(false);
  
  const { isAuthenticated } = useAuth();

  const loadPosts = async () => {
    try {
      const data = await fetchPosts();
      setPosts(data);
      setError(null);
    } catch (err) {
      setError(err.message);
      console.error("Failed to fetch posts:", err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadPosts();
  }, []);

  const handlePostCreated = (newPost) => {
    // Add new post to the top of the list
    setPosts([newPost, ...posts]);
    setShowCreateForm(false);
  };

  return (
    <div className="max-w-6xl mx-auto px-4 py-8">
      <div className="flex gap-8">
        {/* Main feed */}
        <div className="flex-1">
          <div className="flex items-center justify-between mb-6">
            <h1 className="text-2xl font-bold text-gray-900 dark:text-white">
              Community Feed
            </h1>
            {isAuthenticated ? (
              <button
                onClick={() => setShowCreateForm(!showCreateForm)}
                className="flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-full shadow-lg transition-all duration-200 hover:scale-105"
              >
                {showCreateForm ? (
                  <>
                    <X className="h-5 w-5" />
                    <span className="hidden sm:inline">Cancel</span>
                  </>
                ) : (
                  <>
                    <PenSquare className="h-5 w-5" />
                    <span className="hidden sm:inline">Create Post</span>
                  </>
                )}
              </button>
            ) : (
              <Link
                to="/login"
                className="flex items-center gap-2 px-4 py-2 bg-gray-200 dark:bg-gray-700 hover:bg-gray-300 dark:hover:bg-gray-600 text-gray-700 dark:text-gray-200 rounded-full transition-all duration-200"
              >
                <LogIn className="h-5 w-5" />
                <span className="hidden sm:inline">Login to Post</span>
              </Link>
            )}
          </div>
          
          {/* Create Post Form - Collapsible */}
          {showCreateForm && isAuthenticated && (
            <CreatePostForm 
              onPostCreated={handlePostCreated} 
              onCancel={() => setShowCreateForm(false)}
            />
          )}
          
          {isLoading ? (
            <div className="text-center py-12 text-gray-500">
              Loading posts...
            </div>
          ) : error ? (
            <div className="text-center py-12">
              <p className="text-red-500 mb-4">Failed to load posts</p>
              <button
                onClick={loadPosts}
                className="text-blue-600 hover:underline"
              >
                Try again
              </button>
            </div>
          ) : posts.length === 0 ? (
            <div className="text-center py-12 text-gray-500 dark:text-gray-400">
              No posts yet. Be the first to post!
            </div>
          ) : (
            <div className="space-y-4">
              {posts.map((post) => (
                <PostCard
                  key={post.id}
                  post={post}
                  onLikeChange={loadPosts}
                />
              ))}
            </div>
          )}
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
