"""ASGI application entry point."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.routes import router
from app.core.config import settings
from app.schemas.responses import ErrorResponse


class BodySizeLimitMiddleware:
    """Caps incoming body bytes before FastAPI parses multipart data."""

    def __init__(self, app: ASGIApp, maximum_bytes: int) -> None:
        self.app = app
        self.maximum_bytes = maximum_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers", []))
        raw_length = headers.get(b"content-length")
        if raw_length:
            try:
                if int(raw_length) > self.maximum_bytes:
                    await self._send_413(send)
                    return
            except ValueError:
                await self._send_413(send)
                return
        received = 0

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.maximum_bytes:
                    raise BodyTooLargeError
            return message

        await self.app(scope, limited_receive, send)

    @staticmethod
    async def _send_413(send: Send) -> None:
        body = b'{"code":"FILE_TOO_LARGE","detail":"The request exceeds the permitted upload size."}'
        await send({"type": "http.response.start", "status": 413, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})


class BodyTooLargeError(Exception):
    pass


app = FastAPI(title="AEGIS API", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(BodySizeLimitMiddleware, maximum_bytes=settings.max_request_bytes)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Request, __: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=400, content=ErrorResponse(code="INVALID_UPLOAD", detail="Submit exactly one media file using the 'media' field.").model_dump())


@app.exception_handler(BodyTooLargeError)
async def body_too_large_exception_handler(_: Request, __: BodyTooLargeError) -> JSONResponse:
    return JSONResponse(status_code=413, content=ErrorResponse(code="FILE_TOO_LARGE", detail="The request exceeds the permitted upload size.").model_dump())


@app.exception_handler(Exception)
async def unexpected_exception_handler(_: Request, __: Exception) -> JSONResponse:
    # Server-side logs should record the error; clients receive no implementation details.
    return JSONResponse(status_code=500, content=ErrorResponse(code="INTERNAL_ERROR", detail="Unable to process the file. Please try again.").model_dump())


app.include_router(router)
