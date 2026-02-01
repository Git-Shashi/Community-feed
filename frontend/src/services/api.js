/**
 * API service for Community Feed
 * 
 * Centralizes all API calls and handles errors consistently.
 * Uses JWT tokens for authentication.
 */

// Use environment variable for API URL, fallback to localhost for development
const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000/api";

const TOKEN_KEY = "community_feed_tokens";

// ============================================================================
// Token Management
// ============================================================================

function getTokens() {
  try {
    const stored = localStorage.getItem(TOKEN_KEY);
    return stored ? JSON.parse(stored) : null;
  } catch {
    return null;
  }
}

function setTokens(tokens) {
  localStorage.setItem(TOKEN_KEY, JSON.stringify(tokens));
}

function clearTokens() {
  localStorage.removeItem(TOKEN_KEY);
}

// ============================================================================
// Core fetch wrapper with auth
// ============================================================================

async function fetchJSON(url, options = {}, requiresAuth = false) {
  const headers = {
    "Content-Type": "application/json",
    ...options.headers,
  };
  
  // Add auth header if we have tokens
  const tokens = getTokens();
  if (tokens?.access) {
    headers["Authorization"] = `Bearer ${tokens.access}`;
  } else if (requiresAuth) {
    throw new Error("Authentication required");
  }
  
  let response = await fetch(url, {
    ...options,
    headers,
  });
  
  // If 401 and we have refresh token, try to refresh
  if (response.status === 401 && tokens?.refresh) {
    const refreshed = await refreshAccessToken(tokens.refresh);
    if (refreshed) {
      // Retry with new token
      headers["Authorization"] = `Bearer ${refreshed.access}`;
      response = await fetch(url, {
        ...options,
        headers,
      });
    } else {
      // Refresh failed, clear tokens
      clearTokens();
      throw new Error("Session expired. Please login again.");
    }
  }
  
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || error.error || `HTTP ${response.status}`);
  }
  
  return response.json();
}

async function refreshAccessToken(refreshToken) {
  try {
    const response = await fetch(`${API_BASE}/auth/refresh/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh: refreshToken }),
    });
    
    if (response.ok) {
      const data = await response.json();
      const tokens = getTokens();
      const newTokens = { ...tokens, access: data.access };
      if (data.refresh) {
        newTokens.refresh = data.refresh;
      }
      setTokens(newTokens);
      return newTokens;
    }
    return null;
  } catch {
    return null;
  }
}

// ============================================================================
// Auth API
// ============================================================================

/**
 * Register a new user
 */
export async function register(username, email, password, passwordConfirm) {
  const response = await fetch(`${API_BASE}/auth/register/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ 
      username, 
      email, 
      password, 
      password_confirm: passwordConfirm 
    }),
  });
  
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    // Handle validation errors
    if (error.username) throw new Error(error.username[0]);
    if (error.email) throw new Error(error.email[0]);
    if (error.password) throw new Error(error.password[0]);
    if (error.password_confirm) throw new Error(error.password_confirm[0]);
    throw new Error(error.detail || "Registration failed");
  }
  
  return response.json();
}

/**
 * Login and get tokens
 */
export async function login(username, password) {
  const response = await fetch(`${API_BASE}/auth/login/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || "Invalid credentials");
  }
  
  const data = await response.json();
  
  // Store tokens
  setTokens({ access: data.access, refresh: data.refresh });
  
  return data;
}

/**
 * Logout (clear tokens)
 */
export function logout() {
  clearTokens();
}

/**
 * Get current user info
 */
export async function getCurrentUser() {
  return fetchJSON(`${API_BASE}/auth/me/`, {}, true);
}

// ============================================================================
// Posts API
// ============================================================================

/**
 * Fetch paginated list of posts
 */
export async function fetchPosts() {
  return fetchJSON(`${API_BASE}/posts/`);
}

/**
 * Create a new post (requires auth)
 */
export async function createPost(title, content) {
  return fetchJSON(`${API_BASE}/posts/`, {
    method: "POST",
    body: JSON.stringify({ title, content }),
  }, true);
}

/**
 * Fetch a single post with nested comment tree
 */
export async function fetchPost(postId) {
  return fetchJSON(`${API_BASE}/posts/${postId}/`);
}

/**
 * Like a post (requires auth)
 */
export async function likePost(postId) {
  return fetchJSON(`${API_BASE}/posts/${postId}/like/`, {
    method: "POST",
  }, true);
}

/**
 * Unlike a post (requires auth)
 */
export async function unlikePost(postId) {
  return fetchJSON(`${API_BASE}/posts/${postId}/like/`, {
    method: "DELETE",
  }, true);
}

// ============================================================================
// Comments API
// ============================================================================

/**
 * Create a comment on a post (requires auth)
 */
export async function createComment(postId, content, parentId = null) {
  return fetchJSON(`${API_BASE}/posts/${postId}/comments/`, {
    method: "POST",
    body: JSON.stringify({ content, parent_id: parentId }),
  }, true);
}

/**
 * Like a comment (requires auth)
 */
export async function likeComment(commentId) {
  return fetchJSON(`${API_BASE}/comments/${commentId}/like/`, {
    method: "POST",
  }, true);
}

/**
 * Unlike a comment (requires auth)
 */
export async function unlikeComment(commentId) {
  return fetchJSON(`${API_BASE}/comments/${commentId}/like/`, {
    method: "DELETE",
  }, true);
}

// ============================================================================
// Leaderboard API
// ============================================================================

/**
 * Fetch leaderboard (top 5 users by 24h karma)
 */
export async function fetchLeaderboard() {
  return fetchJSON(`${API_BASE}/leaderboard/`);
}
