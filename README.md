# e2e test project skeleton

Independent end-to-end test project for the member-space platform: one directory
per surface, one entry point per surface, one artefact layout shared by all of
them. The suites are driven entirely by environment variables, create only
run-tagged fictional data, and are designed to reproduce on a clean unpack with
nothing else running.

| Surface | Stack | Entry point |
| --- | --- | --- |
| `e2e/api` | pytest + httpx | `pytest e2e/api -m smoke` |
| `e2e/web` | pytest-playwright, Chromium | `pytest e2e/web -m smoke` |
| `e2e/mini` | miniprogram-automator + Jest (TypeScript) | `npm run test:mini` (from `e2e/`) |

## Layout

    .gitignore
    e2e/
        conftest.py          shared fixtures: run id, settings, stub, trace, evidence
        pytest.ini           test paths, markers, browser selection
        requirements.txt     pytest, pytest-playwright, httpx, stub runtime
        package.json         Jest, ts-jest, miniprogram-automator
        jest.config.ts       mini suite config, JUnit reporter
        .env.example         every variable the suites read, with defaults
        api/                 HTTP contract cases and the two session guards
        web/                 workbench, admin console and public site cases
        mini/                DevTools automation driver and the home page case
        fixtures/miniprogram miniature mini program the mini suite opens
        support/             local stub server, bounded request log, guard helpers
        config/              environment parsing, outbound-connection recorder
        demo/                a case that fails on purpose, outside test paths
        reports/             JUnit XML, traces, screenshots, run logs (git-ignored)

## Quick start

    python -m pip install -r e2e/requirements.txt
    python -m playwright install chromium
    npm install --prefix e2e

    export E2E_ENV=test
    export E2E_API_BASE=https://api.example.test
    export E2E_WORKBENCH_URL=https://workbench.example.test
    export E2E_SITE_URL=https://www.example.test

    pytest e2e/api -m smoke
    pytest e2e/web -m smoke
    (cd e2e && npm run test:mini)

On a machine that already holds a Playwright browser cache, point
`PLAYWRIGHT_BROWSERS_PATH` at it instead of downloading the browsers again.

## Configuration

Nothing is read from a file: every setting comes from the process environment,
and `.env.example` documents the full set.

- `E2E_ENV` - `test` or `staging`. `prod` and `production` abort the session
  before any client is built, and the abort is recorded as zero outbound
  connections.
- `E2E_API_BASE`, `E2E_WORKBENCH_URL`, `E2E_SITE_URL` - required; a missing one
  aborts the session and names itself in the error.
- `E2E_MINI_PROJECT_PATH`, `E2E_DEVTOOLS_CLI` - required for the mini suite only.
- `E2E_TARGET` - `stub` (default) points every case at the bundled stand-in so a
  clean unpack reproduces end to end; `live` points the same cases at the three
  addresses above.

## Markers

`smoke`, `loop1`, `loop2`, `loop3`, `loop4`, `sales`, `contract`, `slow`, and
`demo` for the deliberate failure case.

## Artefacts

Each run mints `<yyyymmddThhmmss>-<4 random chars>` and writes under
`reports/<run_id>/`; created data is named `E2E-<run_id>-<label>`. A failing
browser case leaves `trace-<case>.zip`, `failure-<case>.png` and
`last-20-requests.log`; a passing case discards its trace. JUnit XML goes to
`reports/junit.xml` (and `reports/mini-junit.xml` for the mini suite).

## Documentation

`e2e/README.md` holds the surface-by-surface running notes, the artefact layout
and the known limitations. `e2e/.env.example` is the authoritative variable list.

All content in this repository is fictional test data. No credential, host name
or client identifier is stored here; configuration is supplied by the caller's
environment.
