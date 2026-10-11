"""Loopback-only read API with an explicit fixture or synthetic Registry provider."""
from __future__ import annotations

import argparse
import json
import secrets
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, unquote_plus, urlsplit

from toolvault.core.catalog import Catalog, CatalogError
from toolvault.core.generation_store import GenerationError, GenerationStore
from toolvault.core.inventory_registry import RegistryError
from toolvault.core.registry_catalog_adapter import RegistryCatalogAdapter

HERE = Path(__file__).resolve().parents[1]
FIXTURE = HERE / "fixtures" / "catalog-v0.1.json"
SOURCES = HERE / "fixtures" / "sources"
UI = HERE / "ui"
MAX_URL = 2048
CATALOG_PATH = "/api/v1/catalog"
MAX_CATALOG_QUERY = MAX_URL - len(CATALOG_PATH) - 1
MAX_RESPONSE = 256 * 1024
# Exact static allow-lists. Fixture mode keeps the P10 routes byte-for-byte; Registry mode serves the
# P13 Registry Browser and the P12 adapter modules. Paths are matched exactly; nothing else is served.
# B2-P13-01 (accepted contract): the request path is percent-decoded once and the decoded path must equal
# a key below. Encoded spellings of an allowed path (for example /%72egistry.html) are therefore served as
# that same file; they can never reach another file, a directory or a path outside UI.
FIXTURE_STATIC = {"/": "index.html", "/index.html": "index.html",
                  "/app.js": "app.js", "/tokens.css": "tokens.css"}
REGISTRY_STATIC = {
    "/": "registry.html", "/index.html": "registry.html", "/registry.html": "registry.html",
    "/registry-app.js": "registry-app.js", "/registry.css": "registry.css", "/tokens.css": "tokens.css",
    "/browser/adapters/registry/index.js": "browser/adapters/registry/index.js",
    "/browser/adapters/registry/view-models.js": "browser/adapters/registry/view-models.js",
    "/browser/adapters/registry/request-controller.js": "browser/adapters/registry/request-controller.js",
}
STATIC_MEDIA = {".html": "text/html", ".js": "text/javascript", ".css": "text/css"}
CSP = "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"


def _one(params: dict, name: str, default: str = "") -> str:
    values = params.get(name)
    if values is None:
        return default
    if len(values) != 1:
        raise CatalogError(400, "bad_parameter", "Duplicate parameter")
    return values[0]


def _number(value: str, name: str) -> int:
    if not value.isascii() or not value.isdecimal() or len(value) > 9:
        raise CatalogError(400, "bad_parameter", f"Invalid {name}")
    return int(value)


def _next_catalog_target(request_target: str, cursor: str) -> tuple[str, str]:
    """Replace or append a cursor without changing the incoming request encoding."""
    before_fragment, fragment_mark, fragment = request_target.partition("#")
    path, _, query = before_fragment.partition("?")
    fields = query.split("&") if query else []
    cursor_fields = [
        index for index, field in enumerate(fields)
        if unquote_plus(field.partition("=")[0]) == "cursor"
    ]
    if len(cursor_fields) > 1:
        raise CatalogError(400, "bad_parameter", "Duplicate parameter")
    if cursor_fields:
        index = cursor_fields[0]
        raw_name = fields[index].partition("=")[0]
        fields[index] = raw_name + "=" + cursor
    else:
        fields.append("cursor=" + cursor)
    next_query = "&".join(fields)
    next_target = path + "?" + next_query
    if fragment_mark:
        next_target += fragment_mark + fragment
    return next_target, next_query


def make_server(port: int = 8765, catalog: Catalog | None = None, *,
                provider: str = "fixture",
                registry_store: GenerationStore | None = None) -> ThreadingHTTPServer:
    if provider not in {"fixture", "registry"}:
        raise ValueError("invalid provider")
    if provider == "fixture":
        if registry_store is not None:
            raise ValueError("Registry store requires Registry provider")
        catalog = catalog or Catalog(FIXTURE, SOURCES)
    elif catalog is not None or registry_store is None:
        raise ValueError("Registry provider requires one explicit store")

    class Handler(BaseHTTPRequestHandler):
        server_version = "ToolVault/0.1"
        sys_version = ""
        protocol_version = "HTTP/1.1"

        def log_message(self, format, *args):
            # Avoid logging request paths and inspected content.
            pass

        def _headers(self, status: int, content_type: str, size: int):
            # B2-C2-02: from here on the client may have received a status line; a later failure must not
            # be answered with a second response.
            self._response_started = True
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(size))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()

        def _send(self, status: int, data: object, head: bool = False):
            raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            if len(raw) > MAX_RESPONSE:
                raise CatalogError(413, "response_too_large", "Response exceeds limit")
            self._headers(status, "application/json; charset=utf-8", len(raw))
            if not head:
                self.wfile.write(raw)

        def _error(self, status: int, code: str, message: str, head: bool = False):
            self._send(status, {"error": {"code": code, "message": message,
                                           "request_id": secrets.token_hex(8)}}, head)

        def _check_request(self):
            if len(self.path) > MAX_URL:
                raise CatalogError(414, "uri_too_long", "Request URI too long")
            host = self.headers.get("Host", "").lower()
            permitted = {f"127.0.0.1:{self.server.server_port}",
                         f"localhost:{self.server.server_port}"}
            if host not in permitted:
                raise CatalogError(403, "host_denied", "Host is not allowed")
            origin = self.headers.get("Origin")
            if origin is not None and origin.lower() not in {
                    f"http://{host}"}:
                raise CatalogError(403, "origin_denied", "Origin is not allowed")
            if self.headers.get("Transfer-Encoding"):
                raise CatalogError(400, "body_denied", "Request body is not allowed")
            content_length = self.headers.get("Content-Length", "0")
            if not content_length.isascii() or not content_length.isdecimal():
                raise CatalogError(400, "body_denied", "Invalid body length")
            if int(content_length) != 0:
                raise CatalogError(413, "body_denied", "Request body is not allowed")

        def _registry_route(self, parts: list[str], params: dict,
                            head: bool) -> None:
            """Project and serialize under exactly one verified generation pin."""
            if parts == ["api", "v1", "health"]:
                if params:
                    raise CatalogError(400, "bad_parameter", "Unexpected parameter")
                route = "health"
                args = {}
            elif parts == ["api", "v1", "catalog"]:
                if set(params) - {"query", "category", "sort", "cursor", "limit"}:
                    raise CatalogError(400, "bad_parameter", "Unexpected parameter")
                route = "catalog"
                args = {
                    "query": _one(params, "query"),
                    "category": _one(params, "category"),
                    "sort": _one(params, "sort", "name"),
                    "cursor": _one(params, "cursor") if "cursor" in params else None,
                    "limit": _number(_one(params, "limit", "30"), "limit"),
                }
            elif parts == ["api", "v1", "categories"]:
                if set(params) - {"cursor", "limit", "expected_revision"}:
                    raise CatalogError(400, "bad_parameter", "Unexpected parameter")
                route = "categories"
                args = {
                    "cursor": _one(params, "cursor") if "cursor" in params else None,
                    "limit": _number(_one(params, "limit", "30"), "limit"),
                    "expected_revision": (
                        _one(params, "expected_revision")
                        if "expected_revision" in params else None),
                }
            elif len(parts) == 4 and parts[:3] == ["api", "v1", "tools"]:
                if set(params) - {"expected_revision"}:
                    raise CatalogError(400, "bad_parameter", "Unexpected parameter")
                route = "detail"
                args = {
                    "family_id": parts[3],
                    "expected_revision": (
                        _one(params, "expected_revision")
                        if "expected_revision" in params else None),
                }
            elif (len(parts) == 5 and parts[:3] == ["api", "v1", "tools"]
                  and parts[4] == "evidence"):
                if set(params) - {"cursor", "limit", "expected_revision"}:
                    raise CatalogError(400, "bad_parameter", "Unexpected parameter")
                route = "evidence"
                args = {
                    "family_id": parts[3],
                    "cursor": _one(params, "cursor") if "cursor" in params else None,
                    "limit": _number(_one(params, "limit", "30"), "limit"),
                    "expected_revision": (
                        _one(params, "expected_revision")
                        if "expected_revision" in params else None),
                }
            else:
                # Registry mode never reads real candidate source files.
                raise CatalogError(404, "not_found", "Unknown resource")

            with registry_store.pin() as pinned:
                adapter = RegistryCatalogAdapter(pinned.registry)
                if route == "health":
                    result = {"status": "ok", "api_version": "0.1",
                              "catalog_revision": adapter.revision}
                else:
                    result = getattr(adapter, route)(**args)
                    if route in {"catalog", "categories", "evidence"}:
                        cursor = result["next_cursor"]
                        if cursor is not None:
                            target, query = _next_catalog_target(self.path, cursor)
                            query_cap = (MAX_CATALOG_QUERY if route == "catalog"
                                         else 1024)
                            if len(target) > MAX_URL or len(query) > query_cap:
                                raise CatalogError(414, "uri_too_long",
                                                   "Next page URI is too long")
                # Serialization, size check and socket write occur before pin closes.
                self._send(200, result, head)

        def _route(self, head: bool = False):
            self._check_request()
            parsed = urlsplit(self.path)
            path = unquote(parsed.path)
            query_limit = MAX_CATALOG_QUERY if path == CATALOG_PATH else 1024
            if len(parsed.query) > query_limit:
                raise CatalogError(414, "uri_too_long", "Query is too long")
            try:
                params = parse_qs(parsed.query, keep_blank_values=True, strict_parsing=True,
                                  max_num_fields=8)
            except ValueError:
                raise CatalogError(400, "bad_parameter", "Invalid query") from None
            static = REGISTRY_STATIC if provider == "registry" else FIXTURE_STATIC
            if path in static:
                if params:
                    raise CatalogError(400, "bad_parameter", "Unexpected parameter")
                filename = static[path]
                raw = (UI / filename).read_bytes()
                media = STATIC_MEDIA[Path(filename).suffix]
                self._headers(200, media + "; charset=utf-8", len(raw))
                if not head:
                    self.wfile.write(raw)
                return
            if not path.startswith("/api/v1/"):
                raise CatalogError(404, "not_found", "Unknown resource")
            parts = path.strip("/").split("/")
            if provider == "registry":
                self._registry_route(parts, params, head)
                return
            if parts == ["api", "v1", "health"]:
                if params:
                    raise CatalogError(400, "bad_parameter", "Unexpected parameter")
                result = {"status": "ok", "api_version": "0.1",
                          "catalog_revision": catalog.revision}
            elif parts == ["api", "v1", "catalog"]:
                if set(params) - {"query", "category", "sort", "cursor", "limit"}:
                    raise CatalogError(400, "bad_parameter", "Unexpected parameter")
                result = catalog.catalog(
                    query=_one(params, "query"), category=_one(params, "category"),
                    sort=_one(params, "sort", "name"),
                    cursor=_one(params, "cursor") if "cursor" in params else None,
                    limit=_number(_one(params, "limit", "30"), "limit"))
                if result["next_cursor"] is not None:
                    next_target, next_query = _next_catalog_target(
                        self.path, result["next_cursor"])
                    if len(next_query) > MAX_CATALOG_QUERY or len(next_target) > MAX_URL:
                        raise CatalogError(414, "uri_too_long", "Next page URI is too long")
            elif len(parts) >= 4 and parts[:3] == ["api", "v1", "tools"]:
                tool_id = parts[3]
                if len(parts) == 4:
                    if params:
                        raise CatalogError(400, "bad_parameter", "Unexpected parameter")
                    result = catalog.detail(tool_id)
                elif len(parts) == 5 and parts[4] == "evidence":
                    if set(params) - {"cursor", "limit"}:
                        raise CatalogError(400, "bad_parameter", "Unexpected parameter")
                    result = catalog.evidence(
                        tool_id, _one(params, "cursor") if "cursor" in params else None,
                        _number(_one(params, "limit", "30"), "limit"))
                elif len(parts) == 7 and parts[4] == "sources" and parts[6] == "preview":
                    if set(params) - {"offset_line", "limit"}:
                        raise CatalogError(400, "bad_parameter", "Unexpected parameter")
                    result = catalog.preview(
                        tool_id, parts[5],
                        _number(_one(params, "offset_line", "1"), "offset_line"),
                        _number(_one(params, "limit", "80"), "limit"))
                else:
                    raise CatalogError(404, "not_found", "Unknown resource")
            else:
                raise CatalogError(404, "not_found", "Unknown resource")
            self._send(200, result, head)

        def _response_already_started(self, exc: BaseException | None = None) -> bool:
            # B2-C2-02: once a status line may have reached the client, or the client connection itself failed
            # (BrokenPipe/ConnectionReset/ConnectionAborted), never send a second response; drop the connection
            # instead. Any pin was already released by its context manager while the exception unwound.
            if self._response_started or isinstance(exc, ConnectionError):
                self.close_connection = True
                return True
            return False

        def _handle(self, head: bool = False):
            self._response_started = False
            try:
                self._route(head)
            except CatalogError as exc:
                if not self._response_already_started(exc):
                    self._error(exc.status, exc.code, exc.message, head)
            except (GenerationError, RegistryError, sqlite3.Error, OSError, ValueError) as exc:
                if self._response_already_started(exc):
                    return
                if provider == "registry":
                    self._error(503, "catalog_unavailable",
                                "Published catalog is unavailable", head)
                else:
                    self._error(500, "internal_error", "Request failed", head)

        def do_GET(self):
            self._handle()

        def do_HEAD(self):
            self._handle(True)

        def _no_mutation(self):
            try:
                self._check_request()
                self._error(405, "method_not_allowed", "Read-only service")
            except CatalogError as exc:
                self._error(exc.status, exc.code, exc.message)

        do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = _no_mutation

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main():
    parser = argparse.ArgumentParser(description="ToolVault read-only server")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--provider", choices=("fixture", "registry"), default="fixture")
    parser.add_argument("--registry-root", type=Path)
    parser.add_argument("--registry-id")
    args = parser.parse_args()
    if args.provider == "registry":
        if args.registry_root is None or args.registry_id is None:
            parser.error("Registry provider requires --registry-root and --registry-id")
        store = GenerationStore.open(args.registry_root, args.registry_id)
        server = make_server(args.port, provider="registry", registry_store=store)
    else:
        if args.registry_root is not None or args.registry_id is not None:
            parser.error("Registry options require --provider registry")
        server = make_server(args.port)
    print(f"ToolVault read-only: http://127.0.0.1:{server.server_port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
