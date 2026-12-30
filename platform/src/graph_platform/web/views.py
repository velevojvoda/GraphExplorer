"""Views of the web page. They only pass data between the page and the platform."""

import logging
from urllib.parse import urlencode

from django.apps import apps
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from graph_platform import WorkspaceNotFoundError

logger = logging.getLogger(__name__)

PARAMETER_PREFIX = "param-"

@require_GET
def index(request):
    """Show the page with the loaded graph, drawn by the chosen visualizer."""
    return _page(request, visualizer_id=request.GET.get("visualizer", ""))


@require_POST
def load_graph(request):
    """Load a graph with the chosen data source, then show the page."""
    data_source_id = request.POST.get("data_source", "")
    visualizer_id = request.POST.get("visualizer", "")
    params = {
        name.removeprefix(PARAMETER_PREFIX): value.strip()
        for name, value in request.POST.items()
        if name.startswith(PARAMETER_PREFIX) and value.strip()
    }
    try:
        _platform().load_graph(data_source_id, **params)
    except Exception as error:  # a plugin may raise any error
        logger.exception("Loading with data source '%s' failed", data_source_id)
        return _page(
            request,
            visualizer_id=visualizer_id,
            data_source_id=data_source_id,
            params=params,
            error=f"The graph could not be loaded. {error}",
        )
    return _redirect_to_page(visualizer_id)


@require_POST
def select_workspace(request, workspace_id):
    """Make the chosen workspace active, then show the page."""
    return _change_workspace(request, _platform().select_workspace, workspace_id)


@require_POST
def close_workspace(request, workspace_id):
    """Close the chosen workspace, then show the page."""
    return _change_workspace(request, _platform().close_workspace, workspace_id)


def _change_workspace(request, change, workspace_id):
    """Call change with the workspace id and show the page, with an error if it fails."""
    visualizer_id = request.POST.get("visualizer", "")
    try:
        change(workspace_id)
    except WorkspaceNotFoundError as error:
        return _page(request, visualizer_id=visualizer_id, error=str(error))
    return _redirect_to_page(visualizer_id)


@require_POST
def add_search(request):
    """Search the graph of the active workspace, then show the page."""
    text = request.POST.get("search", "")
    return _change_queries(request, lambda workspace: workspace.search(text), search_text=text)


@require_POST
def add_filter(request):
    """Filter the graph of the active workspace, then show the page."""
    text = request.POST.get("filter", "")
    return _change_queries(request, lambda workspace: workspace.filter(text), filter_text=text)


@require_POST
def remove_query(request, position):
    """Remove one search or filter of the active workspace, then show the page."""
    return _change_queries(request, lambda workspace: workspace.remove_query(position))


@require_POST
def reset_queries(request):
    """Remove all searches and filters of the active workspace, then show the page."""
    return _change_queries(request, lambda workspace: workspace.reset())


def _change_queries(request, change, **entered):
    """Call change with the active workspace and show the page.

    If it fails, the page shows the error and keeps the text the user entered.
    """
    visualizer_id = request.POST.get("visualizer", "")
    workspace = _platform().active_workspace
    if workspace is None:
        return _page(request, visualizer_id=visualizer_id, error="Load a graph first.")
    try:
        change(workspace)
    except ValueError as error:  # FilterError is also a ValueError
        return _page(request, visualizer_id=visualizer_id, error=str(error), **entered)
    return _redirect_to_page(visualizer_id)


@require_POST
def run_command(request):
    """Run a terminal command, then show the page with its output in the terminal."""
    _terminal().run(request.POST.get("command", ""))
    return _redirect_to_page(request.POST.get("visualizer", ""), fragment="#command")


def _redirect_to_page(visualizer_id, fragment=""):
    """Redirect to the page, so that refreshing it does not repeat the action."""
    query = urlencode({"visualizer": visualizer_id})
    return redirect(f"{reverse('graph_platform:index')}?{query}{fragment}")


def _platform():
    """Return the platform created when the server started."""
    return apps.get_app_config("graph_platform").platform


def _terminal():
    """Return the terminal created when the server started."""
    return apps.get_app_config("graph_platform").terminal


def _page(
    request, visualizer_id, data_source_id="", params=None, error="", search_text="", filter_text=""
):
    """Return the whole page. The status is 400 if there is an error to show."""
    platform = _platform()
    if not visualizer_id and platform.visualizers:
        visualizer_id = platform.visualizers[0].identifier()
    if not data_source_id and platform.data_sources:
        data_source_id = platform.data_sources[0].identifier()

    graph_html = ""
    if platform.active_workspace is not None:
        try:
            graph_html = platform.render(visualizer_id)
        except Exception as render_error:  # a plugin may raise any error
            logger.exception("Rendering with visualizer '%s' failed", visualizer_id)
            error = error or f"The graph could not be drawn. {render_error}"

    context = {
        "data_sources": _data_source_choices(platform, data_source_id, params or {}),
        "visualizers": [
            {
                "id": plugin.identifier(),
                "name": plugin.name(),
                "selected": plugin.identifier() == visualizer_id,
            }
            for plugin in platform.visualizers
        ],
        "visualizer_id": visualizer_id,
        "graph_html": graph_html,
        "error": error,
        "workspaces": platform.workspaces,
        "active_workspace": platform.active_workspace,
        "search_text": search_text,
        "filter_text": filter_text,
        "terminal_history": _terminal().history,
    }
    return render(request, "graph_platform/index.html", context, status=400 if error else 200)


def _data_source_choices(platform, selected_id, params):
    """Return the data sources for the form, with the values the user already entered."""
    choices = []
    for plugin in platform.data_sources:
        selected = plugin.identifier() == selected_id
        choices.append({
            "id": plugin.identifier(),
            "name": plugin.name(),
            "selected": selected,
            "parameters": [
                {
                    "field": PARAMETER_PREFIX + name,
                    "label": name.replace("_", " ").capitalize(),
                    "value": params.get(name, "") if selected else "",
                }
                for name in plugin.parameters()
            ],
        })
    return choices