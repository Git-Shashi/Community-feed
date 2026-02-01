"""
URL Configuration for the core app.
"""

from django.urls import path
from . import views

urlpatterns = [
    path("posts/", views.PostListView.as_view(), name="post-list"),
    path("posts/<int:pk>/", views.PostDetailView.as_view(), name="post-detail"),
    path("posts/<int:pk>/like/", views.PostLikeView.as_view(), name="post-like"),
    path("comments/<int:pk>/like/", views.CommentLikeView.as_view(), name="comment-like"),
    path("leaderboard/", views.LeaderboardView.as_view(), name="leaderboard"),
]
