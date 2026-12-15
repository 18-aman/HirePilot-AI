"""Same-origin routing for the built React application."""
from pathlib import PurePosixPath

from starlette.exceptions import HTTPException
from starlette.staticfiles import StaticFiles


class ReactApplication(StaticFiles):
    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except HTTPException as error:
            parts = PurePosixPath(path).parts
            if (error.status_code != 404 or scope["method"] not in ("GET", "HEAD")
                    or not parts or parts[0] in ("assets", "models") or PurePosixPath(path).suffix):
                raise
            return await super().get_response("index.html", scope)


class SameOriginAPI:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"].startswith("/api/"):
            scope = {**scope, "path": scope["path"][4:]}
            if scope.get("raw_path", b"").startswith(b"/api/"):
                scope["raw_path"] = scope["raw_path"][4:]
        await self.app(scope, receive, send)
