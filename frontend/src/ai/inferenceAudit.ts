import type { InferenceSource } from "../types/contracts";

export interface InferenceAuditEvent {
  at: string;
  source: InferenceSource;
  mode: string;
  note: string;
}

const events: InferenceAuditEvent[] = [];

export function recordInferenceSource(source: InferenceSource, mode: string): InferenceAuditEvent {
  const event: InferenceAuditEvent = {
    at: new Date().toISOString(),
    source,
    mode,
    note: "Observed after execution. This log is not a control that prevents data egress.",
  };
  events.push(event);
  return event;
}

export function listInferenceEvents(): InferenceAuditEvent[] {
  return [...events];
}
