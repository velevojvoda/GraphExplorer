"""Tests for the web page. The platform is replaced by one with stub plugins."""

import django
import pytest
from django.apps import apps
from django.conf import settings
from django.test import Client
from django.urls import include, path

from graph_platform import Platform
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