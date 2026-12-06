/**
 * Smoke case for the mini program suite: enable automation in DevTools, open
 * the fixture home page and assert on the rendered tree. The run log is
 * written to <artifacts>/mini-run-<runId>.log for the delivery evidence.
 */

import { mkdirSync, writeFileSync } from 'fs';
import * as path from 'path';
import { loadMiniConfig, MiniConfig } from './config';
import { DevtoolsSession, openDevtools, waitForPage } from './devtools';

let config: MiniConfig;
let session: DevtoolsSession | null = null;
const logLines: string[] = [];

function log(line: string): void {
  const stamped = new Date().toISOString() + ' ' + line;
  logLines.push(stamped);
  process.stdout.write(stamped + '\n');
}

function writeRunLog(): string {
  const dir = path.resolve(process.cwd(), config.artifactsDir);
  mkdirSync(dir, { recursive: true });
  const file = path.join(dir, 'mini-run-' + config.runId + '.log');
  writeFileSync(file, logLines.join('\n') + '\n', 'utf8');
  return file;
}

describe('mini program smoke', () => {
  beforeAll(async () => {
    config = loadMiniConfig();
    log('run_id=' + config.runId + ' env=' + config.env);
    log('project=' + config.projectPath);
    log('devtools_cli=' + config.devtoolsCli);
    session = await openDevtools(config);
    log(
      'devtools automation enabled in ' + session.elapsedMs + 'ms (cli exit ' +
        String(session.cliExitCode) + ')',
    );
    log('simulator ready after ' + session.readyElapsedMs + 'ms');
  }, 240000);

  afterAll(async () => {
    const file = writeRunLog();
    log('run log written to ' + file);
    // Await the disconnect: an open automation socket keeps the Node event
    // loop alive long after jest has printed its summary, which turns a green
    // run into a hung CI job.
    if (session) {
      await session.mini.disconnect();
    }
  });

  it('opens the home page', async () => {
    if (!session) throw new Error('devtools session was not established');

    // The project config opens this page on launch, so the assertion starts
    // from what the simulator actually shows instead of forcing a navigation
    // the harness would have to fight the DevTools window for.
    const page = await waitForPage(session.mini, config.launchTimeoutMs);
    log('current page=' + page.path);
    expect(page.path).toBe('pages/index/index');

    const title = await page.$('#hero-title');
    expect(title).not.toBeNull();
    const titleText = (await title!.text()).trim();
    log('hero title="' + titleText + '"');
    expect(titleText).toBe('E2E Fixture Home');

    // Page data proves the page lifecycle ran, the element query proves the
    // rendered tree exists: together they cover render and state, not just
    // a response from the automation channel.
    const data = (await page.data()) as { readyText?: string };
    log('page data readyText="' + String(data.readyText) + '"');
    expect(data.readyText).toBe('ready');

    const cards = await page.$$('.card');
    log('rendered cards=' + cards.length);
    expect(cards.length).toBe(2);

    const ready = await page.$('#page-ready');
    expect(ready).not.toBeNull();
    const readyText = (await ready!.text()).trim();
    log('status marker="' + readyText + '"');
    expect(readyText).toBe('ready');
  }, 120000);
});
