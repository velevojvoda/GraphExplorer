# GraphExplorer

A web application for visualizing graph structures, built from a core platform and plugins.
Data source plugins read data and build a graph, visualizer plugins draw it,
and the platform connects them.

## Team

| Member | Index | GitHub |
|---|---|---|
| Anja Radanov | SV 59/2024 | radanovanja123-source |
| Nikolina Mihajlović | SV 26/2024 | ninoliinaa |
| Filip Nađ | SV 32/2024 | velevojvoda |

## Project structure

| Folder | Package | Description |
|---|---|---|
| `api` | `graph_api` | Graph model (`Graph`, `Node`, `Edge`) and plugin abstractions (`DataSourcePlugin`, `VisualizerPlugin`) |
| `platform` | `graph_platform` | Core: plugin discovery, communication with plugins, search and filter |
| `json_data_source` | `json_data_source` | Data source plugin for JSON |
| `xml_data_source` | `xml_data_source` | Data source plugin for XML |
| `simple_visualizer` | `simple_visualizer` | Simple visualizer plugin |
| `block_visualizer` | `block_visualizer` | Block visualizer plugin |
| `graph_explorer` | — | Django web application |

The platform and all plugins depend on `api`. The Django application uses the platform and the plugins.

## Requirements

- Python 3.10 or newer
- Git

## Installation

```bash
git clone https://github.com/velevojvoda/GraphExplorer.git
cd GraphExplorer
```

Create and activate a virtual environment:

**Linux / macOS**
```bash
python3 -m venv venv
source venv/bin/activate
```

**Windows (Command Prompt)**
```bat
python -m venv venv
venv\Scripts\activate
```

**Windows (PowerShell)**
```powershell
python -m venv venv
venv\Scripts\Activate.ps1
```

Then install everything:

```bash
pip install -r requirements.txt
```

`requirements.txt` installs Django, pytest and all project components in editable mode
(`pip install -e`), so changes in the code are visible without reinstalling.

Every developer creates their own virtual environment; it is not committed to git.

> **Note:** entry points are written when a component is installed. After changing a
> `pyproject.toml` (for example, registering a new plugin), reinstall that component:
> `pip install -e <folder>`.

## Running the tests

```bash
pytest
```

## Running the application

```bash
cd graph_explorer
python manage.py migrate
python manage.py runserver
```

Open http://127.0.0.1:8000/ in a browser.

## Adding a plugin

A plugin is a separate package that depends on `graph-explorer-api`, subclasses
`DataSourcePlugin` or `VisualizerPlugin`, and registers itself in its `pyproject.toml`:

```toml
[project.entry-points."graph_explorer.data_sources"]
my_source = "my_package.plugin:MySource"
```

Visualizers use the group `graph_explorer.visualizers`.
After `pip install -e <folder>`, the platform finds the plugin through `PluginManager`.