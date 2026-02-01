import { useState, useEffect } from "react";
import { Trophy } from "lucide-react";
import { Card, CardHeader, CardTitle, CardContent } from "../ui/Card";
import { fetchLeaderboard } from "../../services/api";

/**
 * Leaderboard widget showing top 5 users by karma in last 24h.
 * 
 * Polls the API periodically to keep data fresh.
 */
export function Leaderboard() {
  const [leaders, setLeaders] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadLeaderboard = async () => {
    try {
      const data = await fetchLeaderboard();
      setLeaders(data.leaderboard || []);
      setError(null);
    } catch (err) {
      setError(err.message);
      console.error("Failed to fetch leaderboard:", err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadLeaderboard();
    
    // Refresh every 30 seconds
    const interval = setInterval(loadLeaderboard, 30000);
    return () => clearInterval(interval);
  }, []);

  const getRankEmoji = (index) => {
    switch (index) {
      case 0: return "🥇";
      case 1: return "🥈";
      case 2: return "🥉";
      default: return `${index + 1}.`;
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Trophy className="h-5 w-5 text-yellow-500" />
          Top Contributors (24h)
        </CardTitle>
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <div className="text-center py-4 text-gray-500">Loading...</div>
        ) : error ? (
          <div className="text-center py-4 text-red-500">
            Failed to load leaderboard
          </div>
        ) : leaders.length === 0 ? (
          <div className="text-center py-4 text-gray-500 dark:text-gray-400">
            No activity in the last 24 hours
          </div>
        ) : (
          <ul className="space-y-3">
            {leaders.map((leader, index) => (
              <li
                key={leader.user_id}
                className="flex items-center justify-between"
              >
                <div className="flex items-center gap-2">
                  <span className="w-6 text-center">{getRankEmoji(index)}</span>
                  <span className="font-medium text-gray-700 dark:text-gray-300">
                    {leader.username}
                  </span>
                </div>
                <span className="text-sm font-semibold text-blue-600 dark:text-blue-400">
                  +{leader.karma} karma
                </span>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
