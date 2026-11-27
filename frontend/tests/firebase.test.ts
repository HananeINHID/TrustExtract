import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const firebase = vi.hoisted(() => ({
  initializeApp: vi.fn(),
  initializeAppCheck: vi.fn(),
  getToken: vi.fn(),
  provider: vi.fn(function (this: { key: string }, key: string) { this.key = key; }),
}));
vi.mock("firebase/app", () => ({ initializeApp: firebase.initializeApp }));
vi.mock("firebase/app-check", () => ({
  initializeAppCheck: firebase.initializeAppCheck,
  getToken: firebase.getToken,
  ReCaptchaEnterpriseProvider: firebase.provider,
}));

const settings = {
  VITE_FIREBASE_API_KEY: "offline-web-key",
  VITE_FIREBASE_AUTH_DOMAIN: "offline.invalid",
  VITE_FIREBASE_PROJECT_ID: "offline",
  VITE_FIREBASE_STORAGE_BUCKET: "offline.invalid",
  VITE_FIREBASE_MESSAGING_SENDER_ID: "1",
  VITE_FIREBASE_APP_ID: "offline-app",
  VITE_FIREBASE_APP_CHECK_SITE_KEY: "offline-site",
};
const flags: { FIREBASE_APPCHECK_DEBUG_TOKEN?: boolean } = {};

beforeEach(() => {
  vi.resetModules();
  vi.resetAllMocks();
  for (const [key, value] of Object.entries(settings)) vi.stubEnv(key, value);
  vi.stubEnv("DEV", true);
  vi.stubEnv("VITE_FIREBASE_APP_CHECK_DEBUG", "false");
  delete flags.FIREBASE_APPCHECK_DEBUG_TOKEN;
  vi.stubGlobal("self", flags);
  vi.stubGlobal("window", { location: { hostname: "localhost" } });
  firebase.initializeApp.mockReturnValue({ name: "offline" });
  firebase.initializeAppCheck.mockReturnValue({ app: "offline" });
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("offline Firebase App Check with SDK functions mocked", () => {
  it.each(Object.keys(settings))("guards missing %s without touching Firebase", async key => {
    vi.stubEnv(key, " ");
    const { getFirebaseClients, isFirebaseConfigured } = await import("../src/config/firebase");
    expect(isFirebaseConfigured()).toBe(false);
    expect(() => getFirebaseClients()).toThrow(key);
    expect(firebase.initializeApp).not.toHaveBeenCalled();
    expect(firebase.initializeAppCheck).not.toHaveBeenCalled();
  });

  it("initializes Enterprise App Check once, after the app, with refresh enabled", async () => {
    const { getFirebaseClients } = await import("../src/config/firebase");
    const first = getFirebaseClients();
    expect(getFirebaseClients()).toBe(first);
    expect(firebase.initializeApp).toHaveBeenCalledTimes(1);
    expect(firebase.initializeAppCheck).toHaveBeenCalledExactlyOnceWith(
      first.app, { provider: { key: "offline-site" }, isTokenAutoRefreshEnabled: true },
    );
    expect(firebase.initializeApp.mock.invocationCallOrder[0])
      .toBeLessThan(firebase.initializeAppCheck.mock.invocationCallOrder[0]);
    expect(flags.FIREBASE_APPCHECK_DEBUG_TOKEN).toBeUndefined();
  });

  it("enables the boolean debug flag before initialization on development loopback", async () => {
    vi.stubEnv("VITE_FIREBASE_APP_CHECK_DEBUG", "true");
    firebase.initializeAppCheck.mockImplementation(() => {
      expect(flags.FIREBASE_APPCHECK_DEBUG_TOKEN).toBe(true);
      return {};
    });
    const { getFirebaseClients } = await import("../src/config/firebase");
    getFirebaseClients();
    expect(firebase.initializeAppCheck).toHaveBeenCalledTimes(1);
  });

  it("rejects debug mode on a non-loopback host in development", async () => {
    vi.stubEnv("VITE_FIREBASE_APP_CHECK_DEBUG", "true");
    vi.stubGlobal("window", { location: { hostname: "example.invalid" } });
    const { getFirebaseClients } = await import("../src/config/firebase");
    expect(getFirebaseClients).toThrow(/loopback/);
    expect(firebase.initializeAppCheck).not.toHaveBeenCalled();
  });

  it("ignores debug opt-in and blocks the token probe in production", async () => {
    vi.stubEnv("DEV", false);
    vi.stubEnv("VITE_FIREBASE_APP_CHECK_DEBUG", "true");
    const { getFirebaseClients, verifyFirebaseAppCheck } = await import("../src/config/firebase");
    getFirebaseClients();
    expect(flags.FIREBASE_APPCHECK_DEBUG_TOKEN).toBeUndefined();
    expect(await verifyFirebaseAppCheck()).toMatch(/only in development/);
    expect(firebase.getToken).not.toHaveBeenCalled();
  });

  it("returns only fixed success and failure messages from the development probe", async () => {
    const { verifyFirebaseAppCheck } = await import("../src/config/firebase");
    firebase.getToken.mockResolvedValueOnce({ token: "synthetic-token-never-returned" })
      .mockRejectedValueOnce(new Error("private-provider-detail"));
    expect(await verifyFirebaseAppCheck()).toBe("Firebase App Check verification succeeded.");
    const failure = await verifyFirebaseAppCheck();
    expect(failure).toMatch(/verification failed/i);
    expect(failure).not.toContain("private-provider-detail");
    expect(firebase.getToken).toHaveBeenNthCalledWith(2, { app: "offline" }, true);
  });
});
