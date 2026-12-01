"""SlowAPI integration for FastAPI's lazy included-router contexts."""

from fastapi import Request
from fastapi.routing import iter_route_contexts
from slowapi.middleware import _should_exempt, sync_check_limits
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response
from starlette.routing import Match, Mount


class RouterAwareRateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        app = request.app
        limiter = app.state.limiter
        if not limiter.enabled:
            return await call_next(request)

        handler = None
        # Route contexts expose effective prefixes without flattening or copying routers.
        # Leave mounted applications to their own middleware and limiter state.
        for route in iter_route_contexts(app.routes):
            match, _ = route.matches(request.scope)
            if match == Match.FULL:
                if isinstance(route.original_route, Mount):
                    return await call_next(request)
                handler = route.endpoint
                break
        if _should_exempt(limiter, handler):
            return await call_next(request)

        error_response, inject_headers = sync_check_limits(limiter, request, handler, app)
        if error_response is not None:
            return error_response
        response = await call_next(request)
        if inject_headers:
            response = limiter._inject_headers(response, request.state.view_rate_limit)
        return response
