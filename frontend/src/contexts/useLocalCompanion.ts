import { useCallback, useEffect, useRef, useState } from "react";
import { checkLocalReadiness, validLocalPairingToken, type CompanionReadiness } from "../services/localApiAdapter";
import type { LocalCompanionError } from "../services/localDocuments";

type Readiness = CompanionReadiness | "disconnected" | "checking";
type Pairing = "required" | "entered" | "authenticated" | "invalid" | "format";

export function useLocalCompanion() {
  const token = useRef("");
  const probe = useRef<AbortController | null>(null);
  const [readiness, setReadiness] = useState<Readiness>("disconnected");
  const [pairing, setPairing] = useState<Pairing>("required");

  const disconnect = useCallback(() => {
    probe.current?.abort();
    probe.current = null;
    token.current = "";
    setPairing("required");
    setReadiness("disconnected");
  }, []);

  useEffect(() => () => {
    probe.current?.abort();
    token.current = "";
  }, []);

  const check = useCallback(() => {
    probe.current?.abort();
    const controller = new AbortController();
    probe.current = controller;
    setReadiness("checking");
    queueMicrotask(async () => {
      const { signal } = controller;
      if (signal.aborted) return;
      const result = await checkLocalReadiness(signal).catch(() => "connection-error" as const);
      if (signal.aborted) return;
      probe.current = null;
      setReadiness(result);
    });
    return () => controller.abort();
  }, []);

  function connect(value: string) {
    token.current = value.trim();
    if (!validLocalPairingToken(token.current)) {
      token.current = "";
      setPairing("format");
      return;
    }
    setPairing("entered");
    check();
  }

  function uploadFailed(error: LocalCompanionError) {
    if (error.code === "invalid-token" || error.code === "connection") {
      token.current = "";
      setPairing(error.code === "invalid-token" ? "invalid" : "required");
    }
    if (error.code === "not-ready") setReadiness("not-ready");
  }

  return {
    readiness, pairing, check, connect, disconnect,
    canUpload: readiness === "ready" && (pairing === "entered" || pairing === "authenticated"),
    tokenForUpload: () => token.current,
    authenticated: () => setPairing("authenticated"),
    uploadFailed,
  };
}
