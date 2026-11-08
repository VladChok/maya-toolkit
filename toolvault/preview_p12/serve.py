"""Ordinary-CPython loopback static preview. No Maya/import/execute/mutation API."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os
from urllib.parse import urlsplit
import webbrowser

ROOT = Path(__file__).resolve().parent
FILES = {
    '/': ('index.html','text/html; charset=utf-8'),
    '/index.html': ('index.html','text/html; charset=utf-8'),
    '/app.js': ('app.js','text/javascript; charset=utf-8'),
    '/model.js': ('model.js','text/javascript; charset=utf-8'),
    '/styles.css': ('styles.css','text/css; charset=utf-8'),
    '/tokens.css': ('tokens.css','text/css; charset=utf-8'),
    '/assets/engraved-frame.png': ('assets/engraved-frame.png','image/png'),
    '/assets/category-illustrations.png': ('assets/category-illustrations.png','image/png'),
    '/assets/painted-metal.svg': ('assets/painted-metal.svg','image/svg+xml'),
    '/data/catalog.v1.json': ('data/catalog.v1.json','application/json; charset=utf-8'),
    '/data/sources.v1.json': ('data/sources.v1.json','application/json; charset=utf-8'),
    '/data/top10.v1.json': ('data/top10.v1.json','application/json; charset=utf-8'),
    '/favicon.ico': (None,'image/x-icon'),
}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
       "connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'; "
       "frame-ancestors 'none'; form-action 'none'")


class Handler(BaseHTTPRequestHandler):
    server_version = 'ToolVaultP12Static/1'
    sys_version = ''

    def log_message(self, *_):
        pass

    def reply(self, code, body=b'', content_type='text/plain; charset=utf-8', head=False):
        self.send_response(code)
        self.send_header('Content-Type',content_type)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',CSP)
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.end_headers()
        if not head and body:
            self.wfile.write(body)

    def permitted(self):
        allowed = {f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'}
        host = self.headers.get('Host','')
        origin = self.headers.get('Origin')
        if host not in allowed or (origin is not None and origin != 'http://'+host):
            self.reply(403,b'Only this local preview origin is permitted.\n')
            return False
        return True

    def do_GET(self, head=False):
        if not self.permitted(): return
        if len(self.path)>2048 or any(c in self.path for c in ('%','\\','?','#')):
            self.reply(400,b'Only canonical static asset paths are permitted.\n',head=head)
            return
        path=urlsplit(self.path).path
        if path not in FILES:
            self.reply(404,b'No such preview asset.\n',head=head)
            return
        name,mime=FILES[path]
        if name is None:
            self.reply(204,head=head)
            return
        target=ROOT/name
        if target.is_symlink() or not target.resolve().is_relative_to(ROOT):
            self.reply(404,b'Asset unavailable.\n',head=head)
            return
        try:
            body=target.read_bytes()
        except OSError:
            self.reply(503,b'Preview asset unavailable.\n',head=head)
            return
        self.reply(200,body,mime,head)

    def do_HEAD(self): self.do_GET(head=True)
    def mutation(self): self.reply(405,b'This preview only serves fixed GET/HEAD assets.\n')
    do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = mutation


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=0)
    parser.add_argument('--open-browser',action='store_true')
    args=parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error('port must be between 0 and 65535')
    for name,_ in FILES.values():
        if name is not None and not (ROOT/name).is_file():
            parser.error('Preview assets are incomplete; use the complete source folder')
    with ThreadingHTTPServer(('127.0.0.1',args.port),Handler) as server:
        server.daemon_threads=True
        url=f'http://127.0.0.1:{server.server_port}/'
        print(f'TOOLVAULT_P12_LOCAL_URL={url}',flush=True)
        print(f'TOOLVAULT_P12_STATIC_PID={os.getpid()}; Ctrl+C closes this owned static server.',flush=True)
        if args.open_browser: webbrowser.open(url,new=2)
        try:
            server.serve_forever(poll_interval=.2)
        except KeyboardInterrupt:
            pass


if __name__=='__main__': main()
