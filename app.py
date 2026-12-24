import json
import os
from pathlib import Path
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit

ROUTES = {"users": 8001, "products": 8002, "orders": 8003, "payments": 8004}


def handle(method, path, body):
    resource = path.split("/")[1]
    port = ROUTES.get(resource)
    if not port:
        return 404, {"error": "unknown route"}
    host = os.getenv(f"{resource.upper()}_HOST", "127.0.0.1")
    connection = HTTPConnection(host, port, timeout=5)
    try:
        connection.request(method, path, body, {"Content-Type": "application/json"})
        response = connection.getresponse()
        return response.status, json.loads(response.read())
    finally:
        connection.close()


class Handler(BaseHTTPRequestHandler):
    def dispatch(self):
        try:
            path = urlsplit(self.path).path.rstrip("/")
            if not path and self.command == "GET":
                page = Path(__file__).with_name("index.html").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(page)))
                self.end_headers()
                self.wfile.write(page)
                return
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 <= size <= 65536:
                raise ValueError("invalid request size")
            if path == "/health" and self.command == "GET":
                status, result = 200, {"status": "ok"}
            elif not path.startswith("/"):
                status, result = 404, {"error": "unknown route"}
            else:
                status, result = handle(self.command, path, self.rfile.read(size))
        except (UnicodeError, json.JSONDecodeError, RecursionError):
            status, result = 400, {"error": "invalid JSON"}
        except ValueError as error:
            status, result = 400, {"error": str(error)}
        except (OSError, HTTPException):
            status, result = 502, {"error": "service unavailable"}
        payload = json.dumps(result).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = dispatch


if __name__ == "__main__":
    with HTTPServer((os.getenv("GATEWAY_BIND", "127.0.0.1"), 8000), Handler) as server:
        server.serve_forever()
