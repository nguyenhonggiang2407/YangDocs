"""Bound multipart request bodies before Starlette spools uploaded files."""

from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

from app.workflow import MAX_BYTES


class UploadLimitMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or scope["path"] != "/api/documents"
            or scope["method"] != "POST"
        ):
            return await self.app(scope, receive, send)
        limit = MAX_BYTES + 64 * 1024  # multipart headers and boundary
        lengths = [value for name, value in scope["headers"] if name == b"content-length"]
        if len(lengths) > 1 or (lengths and not lengths[0].isdigit()):
            return await JSONResponse(
                {"detail": "Content-Length không hợp lệ."}, status_code=400
            )(scope, receive, send)
        # Compare bounded decimal strings before converting to avoid huge integer inputs.
        digits = (lengths[0].lstrip(b"0") or b"0") if lengths else b"0"
        length = limit + 1 if len(digits) > len(str(limit)) else int(digits)
        if length > limit:
            return await JSONResponse({"detail": "Mỗi tài liệu tối đa 5 MB."}, status_code=413)(
                scope, receive, send
            )
        received = 0

        async def bounded_receive():
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > limit:
                raise HTTPException(413, "Mỗi tài liệu tối đa 5 MB.")
            return message

        await self.app(scope, bounded_receive, send)
