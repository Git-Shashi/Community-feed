import { useState, useEffect } from "react";
import { PostCard } from "../components/posts/PostCard";
import { Leaderboard } from "../components/leaderboard/Leaderboard";
import { fetchPosts } from "../services/api";

export function FeedPage() {
  const [posts, setPosts] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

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

  return (
    <div className="max-w-6xl mx-auto px-4 py-8">
      <div className="flex gap-8">
        {/* Main feed */}
        <div className="flex-1">
          <h1 className="text-2xl font-bold text-gray-900 dark:text-white mb-6">
            Community Feed
          </h1>
          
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
