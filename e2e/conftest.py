"""Shared fixtures for the api and web suites.

Order of operations matters here, and it is deliberate.

1. The run id is minted first: every artefact directory, every JUnit suite and
   every row the suites create is derived from it.
2. The outbound-connection recorder is installed before anything can dial out,
   so the zero-request claim of AC4 is backed by a witness, not a promise.
3. The environment is validated next. A missing variable or a production
   target aborts the session here, before a client exists (AC3, AC4).
4. Only then is the stub started and its address handed to the suites.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Dict, Iterator, List

import pytest

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import netwatch  # noqa: E402
from config.settings import ConfigError, Settings, dataset_name, load_settings, make_run_id  # noqa: E402
from support.request_log import RequestLog  # noqa: E402
from support.stub import STUB_TOKEN, StubServer  # noqa: E402

REQUEST_TAIL_LINES = 20

# Set by the report hook before fixture teardown runs, so the browser fixture
# knows whether to keep its trace or throw it away.
_FAILED = pytest.StashKey[bool]()

MARKERS = (
    ("smoke", "fast check that the target environment is reachable and coherent"),
    ("loop1", "staff workbench day-to-day loop"),
    ("loop2", "staffing and shift loop"),
    ("loop3", "sales and contract loop"),
    ("loop4", "settlement and reporting loop"),
    ("sales", "sales-facing journeys"),
    ("contract", "contract and billing rules"),
    ("slow", "takes noticeably longer than a smoke case"),
    ("demo", "deliberately failing case that demonstrates the failure evidence"),
)


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--e2e-run-id",
        action="store",
        default=None,
        help="override the generated run id, useful when replaying a CI job",
    )
    parser.addoption(
        "--e2e-artifacts-dir",
        action="store",
        default=None,
        help="root directory for reports, traces and screenshots",
    )


def resolved_artifacts_root(config: pytest.Config) -> Path:
    """The one directory every artefact lands in, whatever the caller's cwd is.

    The JUnit report is written next to the traces instead of being pinned to a
    relative path in addopts, so "reports/" means the same thing whether pytest
    is started from the repository root or from e2e/.
    """
    raw = config.getoption("--e2e-artifacts-dir") or os.environ.get("E2E_ARTIFACTS_DIR")
    root = Path(raw).resolve() if raw else ROOT / "reports"
    root.mkdir(parents=True, exist_ok=True)
    return root


def pytest_configure(config: pytest.Config) -> None:
    for name, description in MARKERS:
        config.addinivalue_line("markers", "%s: %s" % (name, description))
    # An explicit --junitxml on the command line wins; the default is derived
    # from the artefacts root below so "reports/" means one directory only.
    if not config.option.xmlpath:
        config.option.xmlpath = str(resolved_artifacts_root(config) / "junit.xml")


@pytest.fixture(scope="session")
def run_id(request: pytest.FixtureRequest) -> str:
    override = request.config.getoption("--e2e-run-id")
    value = (override or os.environ.get("E2E_RUN_ID") or "").strip() or make_run_id()
    os.environ["E2E_RUN_ID"] = value
    return value


@pytest.fixture(scope="session")
def artifacts_root(request: pytest.FixtureRequest) -> Path:
    return resolved_artifacts_root(request.config)


@pytest.fixture(scope="session")
def artifacts(run_id: str, artifacts_root: Path) -> Path:
    target = artifacts_root / run_id
    target.mkdir(parents=True, exist_ok=True)
    return target


@pytest.fixture(scope="session")
def connection_witness(artifacts: Path) -> Path:
    """Install the socket recorder before anything in the session can dial out."""
    return netwatch.install(artifacts / "outbound-connections.jsonl")


@pytest.fixture(scope="session")
def settings(connection_witness: Path) -> Settings:
    """Validated settings. Aborts the whole session when the environment is unfit."""
    try:
        return load_settings()
    except ConfigError as error:
        pytest.exit(str(error), returncode=2)
        raise AssertionError("unreachable") from error


@pytest.fixture(scope="session")
def stub(settings: Settings) -> Iterator[StubServer]:
    """Local stand-in for the backend, served on the resolved interface."""
    server = StubServer(host=settings.stub_host, port=settings.stub_port).start()
    server.seed_sites(
        [
            {"id": "stub-site-1", "name": "E2E fixture site one", "code": "FX-1"},
            {"id": "stub-site-2", "name": "E2E fixture site two", "code": "FX-2"},
        ]
    )
    try:
        yield server
    finally:
        server.stop()


@pytest.fixture(scope="session")
def request_log() -> RequestLog:
    return RequestLog(limit=20)


@pytest.fixture(scope="session")
def target(settings: Settings, stub: StubServer) -> Dict[str, str]:
    """Where each suite points.

    E2E_TARGET selects the system under test. The default, "stub", boots the
    local stand-in from this package, which is what makes a clean unpack
    reproduce end to end without any external environment. "live" points every
    case at the addresses named by E2E_API_BASE, E2E_WORKBENCH_URL and
    E2E_SITE_URL instead. Both paths use the same cases and the same client.
    """
    if settings.target == "live":
        return {
            "api": settings.api_base,
            "workbench": settings.workbench_url,
            "admin": settings.admin_url,
            "site": settings.site_url,
            "token": STUB_TOKEN,
        }
    origin = stub.base_url
    return {
        "api": origin,
        "workbench": origin + "/workbench",
        "admin": origin + "/admin",
        "site": origin + "/site",
        "token": STUB_TOKEN,
    }


@pytest.fixture(scope="session")
def seeded_rows(run_id: str) -> List[Dict[str, str]]:
    """Rows the api cases create: every name carries the run id prefix."""
    return [
        {
            "id": "stub-site-1",
            "name": dataset_name(run_id, "site-one"),
            "code": dataset_name(run_id, "code-one"),
            "org_id": dataset_name(run_id, "org"),
            "created_by": "e2e-runner",
        },
        {
            "id": "stub-site-2",
            "name": dataset_name(run_id, "site-two"),
            "code": dataset_name(run_id, "code-two"),
            "org_id": dataset_name(run_id, "org"),
            "created_by": "e2e-runner",
        },
    ]


@pytest.fixture(scope="session")
def api_client(target: Dict[str, str], request_log: RequestLog) -> Iterator[Any]:
    """httpx client that records every exchange into the shared request log."""
    import httpx

    def record(response: httpx.Response) -> None:
        request_log.record(
            "api",
            response.request.method,
            str(response.request.url),
            response.status_code,
        )

    with httpx.Client(
        base_url=target["api"],
        timeout=15.0,
        headers={"Authorization": "Bearer " + target["token"]},
        event_hooks={"response": [record]},
    ) as client:
        yield client


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args: Dict[str, Any], target: Dict[str, str]) -> Dict[str, Any]:
    """One context shape for every case: fixed viewport, no stored state."""
    return {
        **browser_context_args,
        "viewport": {"width": 1280, "height": 800},
        "locale": "zh-CN",
        "base_url": target["workbench"].rsplit("/workbench", 1)[0],
    }


@pytest.fixture()
def traced_context(
    browser: Any,
    browser_context_args: Dict[str, Any],
    artifacts: Path,
    request: pytest.FixtureRequest,
) -> Iterator[Any]:
    """A context that records a trace and the tail of its own requests."""
    context = browser.new_context(**browser_context_args)
    context.tracing.start(screenshots=True, snapshots=True, sources=True)
    tail: List[str] = []
    context.on("request", lambda req: tail.append("%s %s" % (req.method, req.url)))
    context.on(
        "response",
        lambda res: tail.append("%s %s -> %d" % (res.request.method, res.url, res.status)),
    )
    try:
        yield context
    finally:
        # A passing case discards its trace: only a failure leaves evidence,
        # so a green run does not fill the report directory with archives.
        failed = request.node.stash.get(_FAILED, False)
        slug = _slug(request.node.name)
        if failed:
            trace_path = artifacts / ("trace-%s.zip" % slug)
            try:
                context.tracing.stop(path=str(trace_path))
                request.node.user_properties.append(("trace", str(trace_path)))
            except Exception:
                context.tracing.stop()
            tail_path = artifacts / ("last-%d-requests.log" % REQUEST_TAIL_LINES)
            tail_path.write_text("\n".join(tail[-REQUEST_TAIL_LINES:]) + "\n", encoding="utf-8")
        else:
            context.tracing.stop()
        context.close()


@pytest.fixture()
def web_page(traced_context: Any) -> Iterator[Any]:
    """A page inside the traced context."""
    page = traced_context.new_page()
    try:
        yield page
    finally:
        page.close()

@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo):  # type: ignore[no-untyped-def]
    """Write the failure evidence before the report is rendered.

    Two artefacts, both next to the run: the tail of the requests the case
    issued, and a screenshot of the page it was driving. pytest-playwright
    writes its own screenshot only when --screenshot is passed, so this
    fallback is what keeps a failed browser case self-describing by default.
    """
    outcome = yield
    report = outcome.get_result()
    if report.when == "call":
        item.stash[_FAILED] = report.failed
    if not report.failed or report.when != "call":
        return

    artifacts = item.funcargs.get("artifacts")
    if not isinstance(artifacts, Path):
        return

    log = item.funcargs.get("request_log")
    if isinstance(log, RequestLog):
        log.write(artifacts / ("last-%d-requests.log" % log.limit))

    page = item.funcargs.get("web_page") or item.funcargs.get("page")
    if page is None:
        return
    shot = artifacts / ("failure-%s.png" % _slug(item.name))
    try:
        page.screenshot(path=str(shot), full_page=True)
    except Exception:  # the browser may already be gone
        return
    item.user_properties.append(("screenshot", str(shot)))


def _slug(name: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_." else "-" for ch in name)