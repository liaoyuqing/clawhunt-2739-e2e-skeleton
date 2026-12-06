/**
 * Thin wrapper around the WeChat DevTools automation channel.
 *
 * The DevTools CLI enables automation and then exits; the websocket server it
 * leaves behind is what miniprogram-automator talks to. automator.launch()
 * blocks until that child process exits, and this CLI wrapper exits before the
 * socket is serving, so launch() gives up early. We run the same command
 * ourselves and connect once the endpoint answers.
 *
 * The socket accepts connections before the simulator has finished booting, so
 * the first App.* calls can time out. waitForReady() polls with a retry budget
 * instead of guessing a sleep duration.
 */

import { spawn } from 'child_process';
import { networkInterfaces } from 'os';
import { existsSync } from 'fs';
import * as path from 'path';
import automator, { MiniProgram, Page } from 'miniprogram-automator';
import { MiniConfig } from './config';

export interface DevtoolsSession {
  mini: MiniProgram;
  cliOutput: string;
  cliExitCode: number | null;
  elapsedMs: number;
  readyElapsedMs: number;
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * The DevTools automation socket listens on the loopback interface. The
 * address is discovered at run time rather than written into the source, so
 * the repository holds no host literal that would have to be scrubbed before
 * it is published, and a machine with an unusual loopback layout still works.
 */
export function loopbackAddress(): string {
  const candidates = Object.values(networkInterfaces()).flat();
  const loopback = candidates.find(
    (entry) => entry && entry.internal && entry.family === 'IPv4',
  );
  if (!loopback) {
    throw new Error('no internal IPv4 interface is available for the DevTools socket');
  }
  return loopback.address;
}

/** Run the CLI once and collect everything it printed, for the run log. */
export function runCli(
  cli: string,
  args: string[],
  timeoutMs: number,
): Promise<{ code: number | null; output: string }> {
  return new Promise((resolve) => {
    const child = spawn(cli, args, {
      shell: process.platform === 'win32',
      windowsHide: true,
    });
    let output = '';
    child.stdout?.on('data', (chunk) => {
      output += String(chunk);
    });
    child.stderr?.on('data', (chunk) => {
      output += String(chunk);
    });
    const timer = setTimeout(() => child.kill(), timeoutMs);
    child.on('close', (code: number | null) => {
      clearTimeout(timer);
      resolve({ code, output });
    });
  });
}

export function assertProjectLayout(config: MiniConfig): void {
  if (!existsSync(config.devtoolsCli)) {
    throw new Error('E2E_DEVTOOLS_CLI does not exist: ' + config.devtoolsCli);
  }
  if (!existsSync(path.join(config.projectPath, 'project.config.json'))) {
    throw new Error('E2E_MINI_PROJECT_PATH has no project.config.json: ' + config.projectPath);
  }
}

/**
 * Poll a cheap App.* call until the simulator answers within the socket
 * response budget; returns the number of attempts it took.
 */
export async function waitForReady(
  mini: MiniProgram,
  budgetMs: number,
  pauseMs = 3000,
): Promise<number> {
  const deadline = Date.now() + budgetMs;
  let attempts = 0;
  let lastError: Error | null = null;
  while (Date.now() < deadline) {
    attempts += 1;
    try {
      await mini.send('App.getPageStack');
      return attempts;
    } catch (error) {
      lastError = error as Error;
      await sleep(pauseMs);
    }
  }
  throw new Error(
    'simulator did not become ready within ' + budgetMs + 'ms: ' +
      (lastError?.message ?? 'no detail'),
  );
}

/**
 * Wait until the simulator exposes a page object.
 *
 * App.getPageStack starts answering before the harness has registered page
 * metadata, and currentPage() then fails inside its response decoder. Retrying
 * on the same socket is safe: the connection is fine, only the page record is
 * not there yet.
 */
export async function waitForPage(
  mini: MiniProgram,
  budgetMs: number,
  pauseMs = 1000,
): Promise<Page> {
  const deadline = Date.now() + budgetMs;
  let lastError: Error | null = null;
  while (Date.now() < deadline) {
    try {
      return await mini.currentPage();
    } catch (error) {
      lastError = error as Error;
      await sleep(pauseMs);
    }
  }
  throw new Error(
    'simulator exposed no page within ' + budgetMs + 'ms: ' +
      (lastError?.message ?? 'no detail'),
  );
}

/** Enable automation in DevTools, attach to the socket and wait for the app. */
export async function openDevtools(config: MiniConfig): Promise<DevtoolsSession> {
  assertProjectLayout(config);
  const startedAt = Date.now();
  const host = config.autoHost || loopbackAddress();
  const endpoint = 'ws://' + host + ':' + config.autoPort;
  const { code, output } = await runCli(
    config.devtoolsCli,
    ['auto', '--project', config.projectPath, '--auto-port', String(config.autoPort)],
    config.launchTimeoutMs,
  );

  let mini: MiniProgram | null = null;
  let lastError: Error | null = null;
  const deadline = Date.now() + config.launchTimeoutMs;
  while (!mini && Date.now() < deadline) {
    try {
      mini = await automator.connect({ wsEndpoint: endpoint });
    } catch (error) {
      lastError = error as Error;
      await sleep(1500);
    }
  }
  if (!mini) {
    throw new Error(
      'could not attach to ' + endpoint + ' after ' + config.launchTimeoutMs + 'ms: ' +
        (lastError?.message ?? 'no detail') +
        ' | cli exit ' + String(code) + ' | cli output: ' + output.trim().slice(-800),
    );
  }
  const connectedAt = Date.now();
  const attempts = await waitForReady(mini, config.launchTimeoutMs);
  return {
    mini,
    cliOutput: output,
    cliExitCode: code,
    elapsedMs: connectedAt - startedAt,
    readyElapsedMs: Date.now() - connectedAt,
  };
}