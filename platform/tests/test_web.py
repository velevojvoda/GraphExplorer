"""Tests for the web page. The platform is replaced by one with stub plugins."""

import django
import pytest
from django.apps import apps
from django.conf import settings
from django.test import Client
from django.urls import include, path

from graph_platform import Platform, Terminal
from test_platform import StubDataSource, StubVisualizer

urlpatterns = [path("", include("graph_platform.web.urls"))]

if not settings.configured:
    settings.configure(
        ALLOWED_HOSTS=["testserver"],
        INSTALLED_APPS=["django.contrib.staticfiles", "graph_platform.web"],
        ROOT_URLCONF=__name__,
        STATIC_URL="static/",
        TEMPLATES=[{
            "BACKEND": "django.template.backends.django.DjangoTemplates",
            "APP_DIRS": True,
        }],
    )
    django.setup()


class BrokenVisualizer(StubVisualizer):
    def render(self, graph):
        raise RuntimeError("drawing failed")


@pytest.fixture
def source():
    return StubDataSource()


@pytest.fixture
def platform(source, monkeypatch):
    platform = Platform(
        [source], [StubVisualizer("first"), StubVisualizer("second"), BrokenVisualizer("zbroken")]
    )
    monkeypatch.setattr(apps.get_app_config("graph_platform"), "platform", platform)
    monkeypatch.setattr(apps.get_app_config("graph_platform"), "terminal", Terminal(platform))
    return platform


@pytest.fixture
def client(platform):
    return Client()


def load(client, **changes):
    data = {"data_source": "stub", "visualizer": "second", "param-file_path": "data.json"}
    return client.post("/load/", {**data, **changes})


def test_page_lists_plugins_and_parameters(client):
    response = client.get("/")
    html = response.content.decode()
    assert response.status_code == 200
    assert "Stub data source" in html and "Stub visualizer" in html
    assert 'name="param-file_path"' in html
    assert "Load a graph to see it here." in html


def test_load_passes_parameters_to_data_source(client, source):
    load(client, **{"param-file_path": " data.json "})
    assert source.calls == [{"file_path": "data.json"}]


def test_load_redirects_and_shows_graph_with_chosen_visualizer(client):
    response = load(client)
    assert response.status_code == 302
    html = client.get(response.url).content.decode()
    assert "<p>second: 2 nodes, 1 edges</p>" in html


def test_visualizer_can_be_changed_without_loading_again(client, source):
    load(client)
    assert "<p>first: 2 nodes" in client.get("/?visualizer=first").content.decode()
    assert len(source.calls) == 1


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"data_source": "missing"}, "does not exist"),
        ({"param-file_path": " "}, "missing parameters: file_path"),
    ],
)
def test_load_error_is_shown(client, changes, message):
    response = load(client, **changes)
    assert response.status_code == 400
    assert message in response.content.decode()


def test_plugin_error_keeps_entered_values(client, source, monkeypatch):
    def fail(**params):
        raise OSError("file not found")

    monkeypatch.setattr(source, "load", fail)
    response = load(client)
    html = response.content.decode()
    assert response.status_code == 400
    assert "file not found" in html and 'value="data.json"' in html


def test_render_error_is_shown(client):
    load(client)
    response = client.get("/?visualizer=zbroken")
    assert response.status_code == 400
    assert "drawing failed" in response.content.decode()


def test_load_accepts_only_post(client):
    assert client.get("/load/").status_code == 405

def test_workspaces_can_be_selected_and_closed(client, platform):
    load(client, **{"param-file_path": "a.json"})
    load(client, **{"param-file_path": "b.json"})
    html = client.get("/").content.decode()
    assert "Close a.json" in html and "Close b.json" in html

    response = client.post("/workspaces/1/select/", {"visualizer": "second"})
    assert response.status_code == 302 and response.url == "/?visualizer=second"
    assert platform.active_workspace.id == 1

    client.post("/workspaces/1/close/")
    assert "Close a.json" not in client.get("/").content.decode()
    assert platform.active_workspace.id == 2


@pytest.mark.parametrize("action", ["select", "close"])
def test_unknown_workspace_shows_error(client, action):
    response = client.post(f"/workspaces/9/{action}/")
    assert response.status_code == 400
    assert "Workspace 9 is not open" in response.content.decode()


@pytest.mark.parametrize("action", ["select", "close"])
def test_workspace_actions_accept_only_post(client, action):
    assert client.get(f"/workspaces/1/{action}/").status_code == 405


def test_search_and_filter_fields_need_a_graph(client):
    assert 'name="search"' not in client.get("/").content.decode()
    load(client)
    html = client.get("/").content.decode()
    assert 'name="search"' in html and 'name="filter"' in html


@pytest.mark.parametrize(
    "url, data",
    [("/search/", {"search": "anja"}), ("/filter/", {"filter": "Name == Anja"})],
)
def test_query_draws_only_matching_nodes(client, url, data):
    load(client)
    response = client.post(url, {**data, "visualizer": "second"})
    assert response.status_code == 302 and response.url == "/?visualizer=second"
    assert "<p>second: 1 nodes, 0 edges</p>" in client.get(response.url).content.decode()


def test_queries_are_applied_one_after_another(client):
    load(client)
    client.post("/filter/", {"filter": "Name != Anja"})
    client.post("/search/", {"search": "anja"})
    html = client.get("/").content.decode()
    assert "0 nodes, 0 edges" in html
    assert "filter: Name != Anja" in html and "search: anja" in html


def test_one_query_can_be_removed(client, platform):
    load(client)
    client.post("/filter/", {"filter": "Name != Anja"})
    client.post("/search/", {"search": "anja"})
    client.post("/queries/0/remove/")
    assert [query.text for query in platform.active_workspace.queries] == ["anja"]
    assert "1 nodes, 0 edges" in client.get("/").content.decode()


def test_reset_returns_to_original_graph(client):
    load(client)
    client.post("/filter/", {"filter": "Name != Anja"})
    client.post("/search/", {"search": "nina"})
    client.post("/queries/reset/")
    assert "2 nodes, 1 edges" in client.get("/").content.decode()


def test_every_workspace_keeps_its_queries(client):
    load(client)
    client.post("/search/", {"search": "anja"})
    load(client)
    assert "2 nodes, 1 edges" in client.get("/").content.decode()
    client.post("/workspaces/1/select/")
    assert "1 nodes, 0 edges" in client.get("/").content.decode()


@pytest.mark.parametrize(
    "url, data, message",
    [
        ("/search/", {"search": "  "}, "The search is empty"),
        ("/filter/", {"filter": "Name"}, "Invalid filter"),
        ("/queries/5/remove/", {}, "There is no query at position 5"),
    ],
)
def test_invalid_query_shows_error_and_keeps_graph(client, url, data, message):
    load(client)
    response = client.post(url, data)
    html = response.content.decode()
    assert response.status_code == 400
    assert message in html and "2 nodes, 1 edges" in html


def test_value_of_wrong_type_shows_error_and_keeps_text(client, source):
    source.graph.update_node("1", {"Age": 25})
    load(client)
    response = client.post("/filter/", {"filter": "Age > abc"})
    html = response.content.decode()
    assert response.status_code == 400
    assert "is int" in html and 'value="Age &gt; abc"' in html


@pytest.mark.parametrize("url", ["/search/", "/filter/", "/queries/0/remove/", "/queries/reset/"])
def test_query_without_graph_shows_error(client, url):
    response = client.post(url)
    assert response.status_code == 400
    assert "Load a graph first." in response.content.decode()


@pytest.mark.parametrize("url", ["/search/", "/filter/", "/queries/0/remove/", "/queries/reset/"])
def test_query_actions_accept_only_post(client, url):
    assert client.get(url).status_code == 405


def test_command_changes_graph_and_shows_output(client):
    load(client)
    response = client.post("/command/", {"command": "create node --id=3", "visualizer": "second"})
    assert response.status_code == 302
    assert response.url == "/?visualizer=second#command"
    html = client.get(response.url).content.decode()
    assert "Node 3 is created." in html and "3 nodes, 1 edges" in html


def test_command_error_is_shown_in_terminal(client):
    load(client)
    client.post("/command/", {"command": "delete node --id=1"})
    html = client.get("/").content.decode()
    assert 'class="failed"' in html and "still has edges" in html
    assert "2 nodes, 1 edges" in html


def test_command_text_is_escaped(client):
    client.post("/command/", {"command": "<script>alert(1)</script>"})
    assert "<script>alert" not in client.get("/").content.decode()


def test_command_accepts_only_post(client):
    assert client.get("/command/").status_code == 405
