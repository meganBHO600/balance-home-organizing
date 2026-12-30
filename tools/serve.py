"""Local preview of the built site: python3 tools/serve.py [port]

Mimics how Cloudflare serves site/: /about finds about.html, and a missing
address returns 404.html with a 404 status. Does not run the Worker, so the
/tips redirects, the editor and database-backed posts are not available here.
"""
import functools, http.server, os, socketserver, sys

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "site")
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 3000

class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_head(self):
        path = self.translate_path(self.path)
        if os.path.isdir(path) and os.path.isfile(os.path.join(path, "index.html")):
            return super().send_head()
        if not os.path.isfile(path):
            if os.path.isfile(path.rstrip("/") + ".html"):
                self.path = self.path.split("?")[0].rstrip("/") + ".html"
                return super().send_head()
            with open(os.path.join(ROOT, "404.html"), "rb") as f:
                body = f.read()
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            import io
            return io.BytesIO(body)
        return super().send_head()

socketserver.ThreadingTCPServer.allow_reuse_address = True
with socketserver.ThreadingTCPServer(("127.0.0.1", PORT), functools.partial(Handler, directory=ROOT)) as httpd:
    print(f"serving {ROOT} at http://localhost:{PORT}")
    httpd.serve_forever()
