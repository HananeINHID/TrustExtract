
import { NER_CATEGORIES, RULE_CATEGORIES } from "../types/contracts";
import type { DetectedEntity, PseudonymCategory } from "../types/contracts";

export type SensitiveSpan = Omit<DetectedEntity, "pseudonym" | "originalValue">;

const categories = new Set<string>([
  ...NER_CATEGORIES,
  ...RULE_CATEGORIES,
  "URL",
]);

export const V1_TOKEN = /\[[A-Z]+_[1-9][0-9]*\]/g;

export function renderPseudonyms(originalText: string, spans: readonly SensitiveSpan[]) {
  const literals = [...originalText.matchAll(V1_TOKEN)];
  const reserved = new Set(literals.map(match => match[0]));
  const counters = new Map<PseudonymCategory, number>();
  const tokens = new Map<string, string>();
  const ids = new Set<string>();
  const mappingTable: Record<string, string> = {};
  const pieces: string[] = [];
  let cursor = 0;

  const entities = [...spans].sort((a, b) => a.startOffset - b.startOffset).map(span => {
    const { id, category, startOffset, endOffset } = span;

    if (!categories.has(category) || ids.has(id) ||
        !Number.isInteger(startOffset) || !Number.isInteger(endOffset) ||
        startOffset < cursor || endOffset <= startOffset || endOffset > originalText.length ||
        literals.some(token => startOffset < token.index + token[0].length && token.index < endOffset)) {
      throw new Error("Sensitive spans must be valid, distinct, and clear of other spans and literal V1 tokens.");
    }

    ids.add(id);

    const originalValue = originalText.slice(startOffset, endOffset);
    const valueKey = JSON.stringify([category, originalValue]);
    let pseudonym = tokens.get(valueKey);

    if (!pseudonym) {
      let index = counters.get(category) ?? 0;

      do {
        pseudonym = `[${category}_${++index}]`;
      } while (reserved.has(pseudonym));

      counters.set(category, index);
      tokens.set(valueKey, pseudonym);
      mappingTable[pseudonym] = originalValue;
    }

    pieces.push(originalText.slice(cursor, startOffset), pseudonym);
    cursor = endOffset;

    return { ...span, originalValue, pseudonym };
  });

  pieces.push(originalText.slice(cursor));

  return {
    entities,
    mappingTable,
    pseudonymizedText: pieces.join(""),
  };
}

/** Add exact occurrences. Reject the whole change if any occurrence overlaps a different span. */
export function addSensitiveValue(
  originalText: string,
  spans: readonly SensitiveSpan[],
  category: PseudonymCategory,
  value: string,
) {
  if (!value) throw new Error("Enter a value from the original text.");

  const updated = [...spans];

  for (let offset = originalText.indexOf(value);
       offset >= 0;
       offset = originalText.indexOf(value, offset + 1)) {

    const end = offset + value.length;

    if (spans.some(span =>
      span.startOffset === offset &&
      span.endOffset === end &&
      span.category === category
    )) {
      continue;
    }

    updated.push({
      id: `manual:${category}:${offset}:${end}`,
      category,
      startOffset: offset,
      endOffset: end,
      source: "manual",
    });
  }

  if (updated.length === spans.length) {
    throw new Error("No new exact occurrence of this value was found in the original text.");
  }

  return renderPseudonyms(originalText, updated);
}
