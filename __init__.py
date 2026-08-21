"""MX Master 4 haptic plugin registration.

The agent-side registry has no tools or hooks to expose. The scoped FastAPI
backend lives in ``dashboard/plugin_api.py`` and is loaded only while this
plugin is enabled.
"""


def register(ctx) -> None:
    """Register no model-callable surface; haptics are event-driven."""

    return None
