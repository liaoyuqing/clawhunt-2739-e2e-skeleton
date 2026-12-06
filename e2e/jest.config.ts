import type { Config } from 'jest';

/**
 * Jest configuration for the mini program smoke suite.
 *
 * The suite is driven by miniprogram-automator: it starts the WeChat DevTools
 * CLI, opens the fixture project and asserts on the rendered home page. All
 * connection parameters come from the environment (never hard-coded), see
 * e2e/README.md and e2e/.env.example.
 */
const config: Config = {
  rootDir: __dirname,
  testEnvironment: 'node',
  testMatch: ['<rootDir>/mini/**/*.test.ts'],
  transform: {
    '^.+\\.ts$': ['ts-jest', { tsconfig: '<rootDir>/tsconfig.json', isolatedModules: true }],
  },
  testTimeout: 180000,
  reporters: [
    'default',
    [
      'jest-junit',
      {
        outputDirectory: process.env.E2E_MINI_JUNIT_DIR || '<rootDir>/reports',
        outputName: 'mini-junit.xml',
        suiteName: 'e2e-mini',
        classNameTemplate: '{classname}',
        titleTemplate: '{title}',
      },
    ],
  ],
  verbose: true,
};

export default config;
