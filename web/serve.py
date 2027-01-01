"""Look at a build the way GitHub Pages serves it: python web/serve.py [port] [folder]

Under /drumscribe/, packed, and kept by the browser for ten minutes. For this PC only.
"""
from email.utils import formatdate
import gzip
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8840
SITE = Path(sys.argv[2] if len(sys.argv) > 2 else Path(__file__).resolve().parents[1] / 'var/pages').resolve()
BASE = '/drumscribe/'
TYPES = {'.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8', '.svg': 'image/svg+xml', '.wasm': 'application/wasm',
         '.js': 'application/javascript; charset=utf-8', '.mjs': 'application/javascript; charset=utf-8', '.zip': 'application/zip'}
PACKED = {}


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def do_GET(self):
        path = self.path.split('?')[0]
        name = path[len(BASE):] or 'index.html'
        file = (SITE / name).resolve()
        if not path.startswith(BASE) or not file.is_relative_to(SITE) or not file.is_file():
            return self.answer(404, b'404', {'Content-Type': 'text/plain'})
        stat = file.stat()
        headers = {'Content-Type': TYPES.get(file.suffix, 'application/octet-stream'), 'Cache-Control': 'max-age=600',
                   'ETag': f'"{stat.st_mtime_ns:x}-{stat.st_size:x}"', 'Last-Modified': formatdate(stat.st_mtime, usegmt=True)}
        if self.headers.get('If-None-Match') == headers['ETag']:
            return self.answer(304, b'', headers)
        data = file.read_bytes()
        if file.suffix in TYPES and file.suffix != '.zip' and 'gzip' in self.headers.get('Accept-Encoding', ''):
            key = file, headers['ETag']
            if key not in PACKED:
                PACKED[key] = gzip.compress(data, 6)
            data, headers['Content-Encoding'] = PACKED[key], 'gzip'
        self.answer(200, data, headers)

    def answer(self, status, data, headers):
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        if status != 304:
            self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == '__main__':
    with ThreadingHTTPServer(('127.0.0.1', PORT), Handler) as server:
        print(f'http://127.0.0.1:{server.server_port}{BASE}', flush=True)
        server.serve_forever()
