import type { BillImpactEstimate } from "../types/bill";

// Same pattern the backend uses to ground dollar figures — only ever
// surfaces an amount that's verbatim in the model's grounded reasoning,
// never a computed or invented one.
const DOLLAR_AMOUNT_RE = /\$\s?[\d,]+(?:\.\d+)?/;

export function firstDollarAmount(points: BillImpactEstimate["points"]): string | null {
  for (const point of points) {
    const match = point.reasoning.match(DOLLAR_AMOUNT_RE);
    if (match) return match[0];
  }
  return null;
}
