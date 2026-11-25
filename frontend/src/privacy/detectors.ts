/** Browser-side regex detectors. NER fusion is not implemented. */

const EMAIL = /[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi;

export function detectEmails(text: string): string[] {
  return text.match(EMAIL) ?? [];
}
