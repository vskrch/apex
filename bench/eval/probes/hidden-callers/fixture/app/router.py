"""Resolve a "METHOD /path" request to a function named in routes.json."""
import importlib
import json
import os

_ROUTES = os.path.join(os.path.dirname(__file__), "routes.json")


def route(request, key):
    """Call the function that routes.json maps the request to."""
    with open(_ROUTES) as f:
        target = json.load(f)[request]
    module_name, func_name = target.rsplit(".", 1)
    module = importlib.import_module(f"app.{module_name}")
    return getattr(module, func_name)(key)
