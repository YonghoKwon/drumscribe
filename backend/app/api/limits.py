"""Reject oversized bodies before Starlette spools multipart uploads to disk."""
from starlette.responses import JSONResponse
from starlette.formparsers import MultiPartException
from ipaddress import ip_address
from urllib.parse import urlsplit

MAX_REQUEST_BYTES = 128 * 1024 * 1024 + 64 * 1024


class BodyTooLarge(MultiPartException):
    pass


class RequestLimits:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        headers = dict(scope['headers'])
        try:
            host = urlsplit('//' + headers.get(b'host', b'').decode('ascii')).hostname
            trusted_host = host == 'localhost' or ip_address(host).is_private
        except (ValueError, UnicodeError):
            trusted_host = False
        if not trusted_host:
            return await JSONResponse({'detail': 'Use localhost or a private LAN IP address'}, 400)(scope, receive, send)
        # Browsers must initiate mutations from this server's own origin.
        if scope['method'] == 'POST':
            origin = headers.get(b'origin')
            expected = scope['scheme'].encode() + b'://' + headers.get(b'host', b'')
            if (origin and origin != expected) or headers.get(b'sec-fetch-site') == b'cross-site':
                return await JSONResponse({'detail': 'Cross-origin requests are not allowed'}, 403)(scope, receive, send)
        try:
            length = int(headers.get(b'content-length', b'0'))
        except ValueError:
            return await JSONResponse({'detail': 'Invalid Content-Length'}, 400)(scope, receive, send)
        if length > MAX_REQUEST_BYTES:
            return await JSONResponse({'detail': 'Request body is too large'}, 413)(scope, receive, send)
        size = 0
        exceeded = False

        async def limited_receive():
            nonlocal size, exceeded
            message = await receive()
            size += len(message.get('body', b''))
            if size > MAX_REQUEST_BYTES:
                exceeded = True
                # Starlette closes multipart temporary files on this exception.
                raise BodyTooLarge('Request body is too large')
            return message

        async def limited_send(message):
            if exceeded and message['type'] == 'http.response.start':
                message = {**message, 'status': 413}
            await send(message)

        try:
            await self.app(scope, limited_receive, limited_send)
        except BodyTooLarge:
            await JSONResponse({'detail': 'Request body is too large'}, 413)(scope, receive, send)
