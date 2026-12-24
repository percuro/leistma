import re

from fastapi import Request
from fastapi.responses import JSONResponse

from app.errors import error_body

# Nearly every request is small JSON; 64 KB is far more than any form needs
MAX_BODY_BYTES = 64 * 1024
# The one exception: a file of the bank, ten years of a busy account at most. It is only read
# after the login was checked (api/routers/accounts.py)
MAX_FILE_BYTES = 5 * 1024 * 1024
_FILE_ROUTE = re.compile(r"(/api)?/v1/accounts/\d+/imports")


def _most(request: Request) -> int:
    takes_file = request.method == "POST" and _FILE_ROUTE.fullmatch(request.url.path)
    return MAX_FILE_BYTES if takes_file else MAX_BODY_BYTES


async def limit_body(request: Request, call_next):
    """Refuse a large body before it is read: FastAPI reads and parses a JSON body before any
    dependency runs. The server enforces Content-Length, so a body cannot be longer than it says.
    A body sent in chunks has no length to check and is refused; browsers, curl and reverse
    proxies send a length."""
    length = request.headers.get("Content-Length")
    if length is not None:
        most = _most(request)
        if not length.isdigit() or int(length) > most:
            body = error_body("request_too_large", "The request is too large", max_kb=most // 1024)
            return JSONResponse(status_code=413, content=body)
    elif "Transfer-Encoding" in request.headers:
        body = error_body("length_required", "Send the request with a Content-Length")
        return JSONResponse(status_code=411, content=body)
    return await call_next(request)
