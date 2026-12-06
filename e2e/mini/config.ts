/**
 * Environment-backed configuration for the mini program suite.
 *
 * Mirrors config/settings.py in the Python suites: nothing is hard-coded, a
 * missing variable names itself, and a production target is refused outright.
 */

export class MiniConfigError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'MiniConfigError';
  }
}

export interface MiniConfig {
  env: string;
  devtoolsCli: string;
  projectPath: string;
  autoPort: number;
  autoHost: string;
  launchTimeoutMs: number;
  runId: string;
  artifactsDir: string;
}

const REQUIRED = ['E2E_ENV', 'E2E_MINI_PROJECT_PATH', 'E2E_DEVTOOLS_CLI'] as const;
const FORBIDDEN = ['prod', 'production'];

/** Build a run id that is unique per invocation: timestamp plus 4 random chars. */
export function makeRunId(now: Date = new Date(), random: () => number = Math.random): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  const stamp =
    String(now.getFullYear()) +
    pad(now.getMonth() + 1) +
    pad(now.getDate()) +
    'T' +
    pad(now.getHours()) +
    pad(now.getMinutes()) +
    pad(now.getSeconds());
  const alphabet = 'abcdefghijklmnopqrstuvwxyz0123456789';
  let suffix = '';
  for (let i = 0; i < 4; i += 1) {
    suffix += alphabet[Math.floor(random() * alphabet.length)];
  }
  return stamp + '-' + suffix;
}

export function loadMiniConfig(source: NodeJS.ProcessEnv = process.env): MiniConfig {
  const missing = REQUIRED.filter((name) => !(source[name] ?? '').trim());
  if (missing.length > 0) {
    throw new MiniConfigError(
      'missing required environment variable(s): ' +
        missing.join(', ') +
        ' - set them before running npm run test:mini (see .env.example)',
    );
  }

  const env = (source.E2E_ENV ?? '').trim().toLowerCase();
  if (FORBIDDEN.includes(env)) {
    throw new MiniConfigError(
      'E2E_ENV=' + env + ' is refused: the mini suite never drives a production build',
    );
  }
  if (env !== 'test' && env !== 'staging') {
    throw new MiniConfigError('E2E_ENV=' + env + ' is not supported, expected test or staging');
  }

  return {
    env,
    devtoolsCli: (source.E2E_DEVTOOLS_CLI ?? '').trim(),
    projectPath: (source.E2E_MINI_PROJECT_PATH ?? '').trim(),
    autoPort: Number((source.E2E_MINI_AUTO_PORT ?? '9420').trim()) || 9420,
    autoHost: (source.E2E_MINI_AUTO_HOST ?? '').trim(),
    launchTimeoutMs: Number((source.E2E_MINI_TIMEOUT ?? '180').trim()) * 1000 || 180000,
    runId: (source.E2E_RUN_ID ?? '').trim() || makeRunId(),
    artifactsDir: (source.E2E_ARTIFACTS_DIR ?? 'reports').trim() || 'reports',
  };
}