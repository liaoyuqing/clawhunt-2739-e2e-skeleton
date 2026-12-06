# e2e

End-to-end test skeleton for the platform: one directory per surface, one
entry point per surface, one artefact layout for all of them.

- `api/` - pytest + httpx against the HTTP API.
- `web/` - pytest + Playwright (Chromium) for the staff workbench, the admin
  console and the public site.
- `mini/` - Jest + miniprogram-automator driving the WeChat DevTools CLI.
- `fixtures/miniprogram/` - the mini program the mini suite opens. Fictional
  content only; it makes no network call.
- `support/` - the local stub, the bounded request log, the guard helpers.
- `config/` - environment parsing and the outbound-connection recorder.
- `demo/` - a deliberately failing case, outside `testpaths`.

## Install

    python -m pip install -r requirements.txt
    python -m playwright install chromium
    npm install --prefix e2e     # only needed for the mini suite

On a machine that already holds a Playwright browser cache, point
`PLAYWRIGHT_BROWSERS_PATH` at it instead of downloading again.

## Configure

Copy `.env.example` to `.env`, fill it in, and export it. Every setting is read
from the process environment; no file is parsed by the suites and no
credential is stored in the repository.

| Variable | Required | Meaning |
| --- | --- | --- |
| `E2E_ENV` | yes | `test` or `staging`. `prod` aborts the session. |
| `E2E_API_BASE` | yes | API base URL, no trailing slash. |
| `E2E_WORKBENCH_URL` | yes | Staff workbench entry point. |
| `E2E_SITE_URL` | yes | Public site entry point. |
| `E2E_MINI_PROJECT_PATH` | mini only | Directory holding `project.config.json`. |
| `E2E_DEVTOOLS_CLI` | mini only | DevTools CLI entry point. |
| `E2E_TARGET` | no | `stub` (default) or `live`. See below. |
| `E2E_ADMIN_URL` | no | Defaults to `E2E_WORKBENCH_URL` + `/admin`. |
| `E2E_ARTIFACTS_DIR` | no | Defaults to `e2e/reports`. |

`E2E_TARGET=stub`, the default, boots the local stand-in from
`support/stub.py` and points every case at it. That is what makes a clean
unpack reproduce end to end with nothing else running. `E2E_TARGET=live`
points the same cases at the addresses above instead.

## Run

From the repository root, or from `e2e/` with the same paths minus the prefix:

    pytest e2e/api -m smoke            # API smoke
    pytest e2e/web -m smoke            # web smoke
    pytest e2e/api e2e/web             # everything
    pytest e2e -m "loop1 or loop2"     # one loop
    npm --prefix e2e run test:mini     # mini suite

Markers: `smoke`, `loop1`, `loop2`, `loop3`, `loop4`, `sales`, `contract`,
`slow`, `demo`.

## Artefacts

Every run mints a run id - `<yyyymmddThhmmss>-<4 random chars>` - and writes
under `reports/<run_id>/`. Data the suites create is named
`E2E-<run_id>-<label>`, so a run can be traced and cleaned up from one string.

`reports/junit.xml` is written on every pytest invocation; the path is resolved
by `conftest.py` from `--e2e-artifacts-dir` or `E2E_ARTIFACTS_DIR`, so it does
not depend on the directory pytest was started from. `reports/` itself is
created on first run and is git-ignored.
A failing browser case also leaves `trace-<case>.zip` (Playwright trace with
DOM snapshots and screenshots), `failure-<case>.png` and
`last-20-requests.log`. A passing case discards its trace.

## Failure evidence

`demo/test_failure_demo.py` fails on purpose and lives outside `testpaths`:

    python -m pytest e2e/demo/test_failure_demo.py -m demo    # from the repo root

It must exit 1 and leave the trace, the screenshot and the JUnit entry above,
with the failing assertion named in `<failure message="...">`.

## Guards

Two properties are checked by `api/test_guards.py`, each by starting an
isolated child `pytest` with a broken environment:

- a missing `E2E_API_BASE` aborts with the variable name in the message;
- `E2E_ENV=prod` aborts and issues no request - the claim is backed by
  `config/netwatch.py`, an audit hook that records every `socket.connect`.

## Known limitations

- `miniprogram-automator` cannot screenshot this DevTools build: the call
  fails with `getPageMetaByWebviewId(...) is null`. The mini suite therefore
  writes a run log instead of a screenshot.
- The mini suite needs a logged-in DevTools. A cold IDE sometimes prints
  `wait IDE port timeout`; open the IDE once before the first run.
- The stub covers the endpoints the skeleton exercises. Add routes as the
  real contract grows.
