"""Веб-сервер пересылает HTTP-запрос приложению без проверки числа."""
import http.client
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WEB_HOST = os.getenv('WEB_HOST', '127.0.0.1')
WEB_PORT = int(os.getenv('WEB_PORT', '38080'))
APP_HOST = os.getenv('APP_HOST', '127.0.0.1')
APP_PORT = int(os.getenv('APP_PORT', '38081'))


# HTTP-обвязка: принять запрос и передать ответ приложения клиенту.
class Proxy(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(6)

    def log_message(self, *args):
        pass

    def reply(self, status, body):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != '/increment':
            self.reply(404, b'{"error":"NOT_FOUND"}')
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if self.headers.get('Transfer-Encoding') or not 0 <= length <= 4096:
                raise ValueError('Размер запроса')
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError('Неполный запрос')
        except (ValueError, OSError):
            self.reply(400, b'{"error":"INVALID_INPUT"}')
            return
        headers = {}
        if 'Content-Type' in self.headers:
            headers['Content-Type'] = self.headers['Content-Type']
        connection = http.client.HTTPConnection(APP_HOST, APP_PORT, timeout=6)
        try:
            connection.request('POST', self.path, body=body, headers=headers)
            response = connection.getresponse()
            data = response.read(65537)
            if len(data) > 65536:
                raise ValueError('Слишком большой ответ')
            status = response.status
        except (OSError, http.client.HTTPException, ValueError):
            self.reply(502, b'{"error":"UPSTREAM_UNAVAILABLE"}')
            return
        finally:
            connection.close()
        self.reply(status, data)


if __name__ == '__main__':
    server = ThreadingHTTPServer((WEB_HOST, WEB_PORT), Proxy)
    server.serve_forever()
