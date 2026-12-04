from django.urls import path

from .views import ForumThreadListCreateView, ForumThreadReponsesView, ForumThreadResoluView

urlpatterns = [
    path(
        "modules/<int:module_id>/forum/",
        ForumThreadListCreateView.as_view(),
        name="forum-fils",
    ),
    path(
        "forum/threads/<int:thread_id>/reponses/",
        ForumThreadReponsesView.as_view(),
        name="forum-reponses",
    ),
    path(
        "forum/threads/<int:thread_id>/resolu/",
        ForumThreadResoluView.as_view(),
        name="forum-resolu",
    ),
]
