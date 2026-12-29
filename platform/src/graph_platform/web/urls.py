"""URLs of the web page."""

from django.urls import path

from graph_platform.web import views

app_name = "graph_platform"

urlpatterns = [
    path("", views.index, name="index"),
    path("load/", views.load_graph, name="load_graph"),
    path("workspaces/<int:workspace_id>/select/", views.select_workspace, name="select_workspace"),
    path("workspaces/<int:workspace_id>/close/", views.close_workspace, name="close_workspace"),
]