"""Identify a browser so its Apple Health import stays its own.

There are no accounts. The browser keeps a random ID in a cookie, and that ID selects its imported
runs. A visitor with no cookie sees the demo data.
"""

from uuid import uuid4

from fastapi import Request, Response

from app.db import valid_viewer

VIEWER_COOKIE = "runsight_viewer"
ONE_YEAR_SECONDS = 365 * 24 * 3600


def viewer_from(request: Request):
    """The viewer ID from the cookie, or None if this browser has never uploaded."""
    return valid_viewer(request.cookies.get(VIEWER_COOKIE))


def ensure_viewer(request: Request, response: Response) -> str:
    """Return this browser's viewer ID, creating and setting one if needed."""
    viewer = viewer_from(request)
    if viewer is None:
        viewer = uuid4().hex
        response.set_cookie(
            VIEWER_COOKIE,
            viewer,
            max_age=ONE_YEAR_SECONDS,
            httponly=True,
            samesite="lax",
            path="/",
        )
    return viewer
