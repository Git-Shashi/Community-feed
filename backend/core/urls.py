"""
URL Configuration for the core app.
"""

from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from . import views

urlpatterns = [
    # Auth endpoints
    path("auth/register/", views.RegisterView.as_view(), name="register"),
    path("auth/login/", views.LoginView.as_view(), name="login"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("auth/me/", views.CurrentUserView.as_view(), name="current-user"),
    
    # Post endpoints
    path("posts/", views.PostListCreateView.as_view(), name="post-list-create"),
    path("posts/<int:pk>/", views.PostDetailView.as_view(), name="post-detail"),
    path("posts/<int:pk>/like/", views.PostLikeView.as_view(), name="post-like"),
    path("posts/<int:post_id>/comments/", views.CommentCreateView.as_view(), name="comment-create"),
    
    # Comment endpoints
    path("comments/<int:pk>/like/", views.CommentLikeView.as_view(), name="comment-like"),
    
    # Leaderboard
    path("leaderboard/", views.LeaderboardView.as_view(), name="leaderboard"),
]
