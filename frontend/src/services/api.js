/**
 * API service for Community Feed
 * 
 * Centralizes all API calls and handles errors consistently.
 */

const API_BASE = "http://localhost:8000/api";

// Demo user ID (in production, this would come from auth)
let currentUserId = 1;

export function setCurrentUserId(id) {
  currentUserId = id;
}

export function getCurrentUserId() {
  return currentUserId;
}

async function fetchJSON(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });
  
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.error || `HTTP ${response.status}`);
  }
  
  return response.json();
}

/**
 * Fetch paginated list of posts
 */
export async function fetchPosts() {
  return fetchJSON(`${API_BASE}/posts/`);
}

/**
 * Fetch a single post with nested comment tree
 */
export async function fetchPost(postId) {
  return fetchJSON(`${API_BASE}/posts/${postId}/`);
}

/**
 * Like a post
 */
export async function likePost(postId) {
  return fetchJSON(`${API_BASE}/posts/${postId}/like/?user_id=${currentUserId}`, {
    method: "POST",
  });
}

/**
 * Unlike a post
 */
export async function unlikePost(postId) {
  return fetchJSON(`${API_BASE}/posts/${postId}/like/?user_id=${currentUserId}`, {
    method: "DELETE",
  });
}

/**
 * Like a comment
 */
export async function likeComment(commentId) {
  return fetchJSON(`${API_BASE}/comments/${commentId}/like/?user_id=${currentUserId}`, {
    method: "POST",
  });
}

/**
 * Unlike a comment
 */
export async function unlikeComment(commentId) {
  return fetchJSON(`${API_BASE}/comments/${commentId}/like/?user_id=${currentUserId}`, {
    method: "DELETE",
  });
}

/**
 * Fetch leaderboard (top 5 users by 24h karma)
 */
export async function fetchLeaderboard() {
  return fetchJSON(`${API_BASE}/leaderboard/`);
}
