"""A local stand-in for the systems the suites talk to.

The stub is a FastAPI app served by uvicorn on an ephemeral port of the
resolved loopback interface. It answers the endpoints the api smoke cases
call and renders the three pages the web smoke cases visit, so a clean
unpacked checkout can run every case without an external environment.

Nothing here shortcuts the suite: the api cases go through a real socket with
a real HTTP client, and the web cases drive a real Chromium against a real
origin.
"""

from __future__ import annotations

import json
import socket
import threading
import time
from typing import Any, Dict, List, Optional

from fastapi import Body, FastAPI, Header, Request
from fastapi.responses import HTMLResponse, JSONResponse
import uvicorn

STUB_TOKEN = "e2e-stub-token"

WORKBENCH_HTML = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>Workbench</title></head>
<body>
  <header data-testid="app-header"><h1>Workbench</h1></header>
  <main>
    <input data-testid="search-input" aria-label="search" />
    <table data-testid="site-table"><tbody>__ROWS__</tbody></table>
  </main>
  <script>
    // Client-side filter, the way the real workbench narrows a long table.
    var box = document.querySelector('[data-testid="search-input"]');
    function apply() {
      var needle = box.value.trim().toLowerCase();
      document.querySelectorAll('[data-testid="site-row"]').forEach(function (row) {
        var hit = !needle || row.textContent.toLowerCase().indexOf(needle) !== -1;
        row.style.display = hit ? '' : 'none';
      });
    }
    box.addEventListener('input', apply);
    box.addEventListener('keydown', function (event) {
      if (event.key === 'Enter') { apply(); }
    });
  </script>
</body></html>"""

ADMIN_HTML = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>Admin Console</title></head>
<body>
  <header data-testid="admin-header"><h1>Admin Console</h1></header>
  <section data-testid="audit-panel">__AUDIT__</section>
</body></html>"""

SITE_HTML = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>Fixture Site</title></head>
<body>
  <header data-testid="site-header"><h1>Fixture Site</h1></header>
  <main data-testid="site-main"><a data-testid="cta" href="/workbench">Enter</a></main>
</body></html>"""


def _free_port(host: str) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind((host, 0))
        return int(probe.getsockname()[1])


def build_app(state: Dict[str, Any]) -> FastAPI:
    app = FastAPI(title="e2e-stub", docs_url=None, redoc_url=None)

    @app.get("/healthz")
    def healthz() -> Dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/v1/sites")
    def list_sites(authorization: Optional[str] = Header(default=None)) -> JSONResponse:
        state["requests"].append("GET /api/v1/sites")
        if authorization != "Bearer " + STUB_TOKEN:
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        return JSONResponse({"items": state["sites"], "total": len(state["sites"])})

    @app.post("/api/v1/sites")
    def create_site(payload: Dict[str, Any] = Body(default_factory=dict)) -> JSONResponse:
        state["requests"].append("POST /api/v1/sites")
        row = dict(payload)
        row.setdefault("id", "stub-%d" % (len(state["sites"]) + 1))
        row.setdefault("created_at", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        state["sites"].append(row)
        return JSONResponse(row, status_code=201)

    @app.get("/api/v1/echo")
    def echo(request: Request) -> Dict[str, Any]:
        state["requests"].append("GET /api/v1/echo")
        return {
            "path": request.url.path,
            "query": dict(request.query_params),
            "user_agent": request.headers.get("user-agent", ""),
        }

    @app.post("/api/v1/echo")
    async def echo_body(request: Request) -> Dict[str, Any]:
        state["requests"].append("POST /api/v1/echo")
        raw = await request.body()
        return {"raw": raw.decode("utf-8", "replace"), "size": len(raw)}

    @app.get("/api/v1/staff", response_class=JSONResponse)
    def list_staff(authorization: str | None = Header(default=None)) -> JSONResponse:
        state["requests"].append("GET /api/v1/staff")
        if authorization != "Bearer " + STUB_TOKEN:
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        return JSONResponse({"items": state["staff"], "total": len(state["staff"])})

    @app.post("/api/v1/staff", response_class=JSONResponse)
    def create_staff(payload: Dict[str, Any] = Body(default_factory=dict)) -> JSONResponse:
        state["requests"].append("POST /api/v1/staff")
        row = dict(payload)
        row.setdefault("id", "stub-staff-%d" % (len(state["staff"]) + 1))
        row.setdefault("created_at", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        state["staff"].append(row)
        return JSONResponse(row, status_code=201)

    @app.get("/workbench", response_class=HTMLResponse)
    def workbench() -> str:
        state["requests"].append("GET /workbench")
        rows = "".join(
            '<tr data-testid="site-row"><td>%s</td><td>%s</td></tr>' % (row.get("name", ""), row.get("code", ""))
            for row in state["sites"]
        )
        return WORKBENCH_HTML.replace("__ROWS__", rows)

    @app.get("/admin", response_class=HTMLResponse)
    def admin() -> str:
        state["requests"].append("GET /admin")
        audit = "".join("<li>%s</li>" % entry for entry in state["requests"][-10:])
        return ADMIN_HTML.replace("__AUDIT__", audit or "<li>none</li>")

    @app.get("/site", response_class=HTMLResponse)
    def site() -> str:
        state["requests"].append("GET /site")
        return SITE_HTML

    return app


class StubServer:
    """Run the stub in a background thread and expose its base url."""

    def __init__(self, host: str, port: int = 0) -> None:
        self.host = host
        self.port = port or _free_port(host)
        self.state: Dict[str, Any] = {"sites": [], "staff": [], "requests": []}
        self._server: Optional[uvicorn.Server] = None
        self._thread: Optional[threading.Thread] = None

    @property
    def base_url(self) -> str:
        return "http://%s:%d" % (self.host, self.port)

    @property
    def request_count(self) -> int:
        return len(self.state["requests"])

    def start(self, timeout: float = 20.0) -> "StubServer":
        config = uvicorn.Config(
            build_app(self.state),
            host=self.host,
            port=self.port,
            log_level="warning",
            lifespan="off",
        )
        self._server = uvicorn.Server(config)
        self._thread = threading.Thread(target=self._server.run, daemon=True, name="e2e-stub")
        self._thread.start()
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                with socket.create_connection((self.host, self.port), timeout=0.5):
                    return self
            except OSError:
                time.sleep(0.05)
        raise RuntimeError("e2e stub did not start on %s" % self.base_url)

    def stop(self) -> None:
        if self._server is not None:
            self._server.should_exit = True
        if self._thread is not None:
            self._thread.join(timeout=10)

    def seed_sites(self, rows: List[Dict[str, Any]]) -> None:
        self.state["sites"] = rows

    def seed_staff(self, rows: List[Dict[str, Any]]) -> None:
        self.state["staff"] = rows

    def as_json(self) -> str:
        return json.dumps(self.state["requests"], ensure_ascii=False)