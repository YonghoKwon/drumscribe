"""Read individual members with HTTP Range, never downloading the 90 GB archive."""
import io
from urllib.request import Request, urlopen


class RemoteZipFile(io.RawIOBase):
    def __init__(self, url):
        self.url = url
        with urlopen(Request(url, method='HEAD'), timeout=60) as response:
            self.length = int(response.headers['Content-Length'])
        self.position = 0
        self.downloaded = 0

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=0):
        self.position = (0 if whence == 0 else self.position if whence == 1 else self.length) + offset
        return self.position

    def read(self, size=-1):
        if size < 0:
            size = self.length - self.position
        size = min(size, self.length - self.position)
        if size <= 0:
            return b''
        end = self.position + size - 1
        req = Request(self.url, headers={'Range': f'bytes={self.position}-{end}'})
        with urlopen(req, timeout=120) as response:
            if response.status != 206:
                raise RuntimeError('Server ignored Range; full archive download refused')
            data = response.read(size)
        self.position += len(data)
        self.downloaded += len(data)
        return data
