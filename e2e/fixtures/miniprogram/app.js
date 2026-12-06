// Fixture mini program for the e2e/mini smoke suite. No network calls.
App({
  globalData: { fixture: true },
  onLaunch() {
    this.globalData.launchedAt = Date.now();
  },
});
