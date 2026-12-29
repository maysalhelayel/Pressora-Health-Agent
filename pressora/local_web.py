"""Optional same-machine browser entry point. No upload directory or external listener."""
import asyncio

import flet as ft
from fastapi import FastAPI, Request, Response
from starlette.middleware.trustedhost import TrustedHostMiddleware
import uvicorn

from pressora.app import main
from pressora.ecg.images import MAX_BYTES
from pressora.ecg.uploads import take


def create_app(target=main):
    app = FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=["127.0.0.1","localhost"])

    @app.put("/image/{key}")
    async def receive(key: str, request: Request):
        if request.headers.get("origin",str(request.base_url).rstrip("/")) != str(request.base_url).rstrip("/"):
            return Response(status_code=403)
        callback = take(key)
        if callback is None:
            return Response(status_code=404)
        content = bytearray()
        async for chunk in request.stream():
            if len(content)+len(chunk) > MAX_BYTES:
                await asyncio.to_thread(callback,b"")
                return Response(status_code=413)
            content.extend(chunk)
        await asyncio.to_thread(callback,bytes(content))
        return Response(status_code=200)

    app.mount("/",ft.app(target=target,export_asgi_app=True,web_renderer=ft.WebRenderer.CANVAS_KIT))
    return app


if __name__ == "__main__":
    uvicorn.run(create_app(),host="127.0.0.1",port=8550,access_log=False)

