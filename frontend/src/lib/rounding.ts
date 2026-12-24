/** An amount nobody knows exactly: to ten euros, so that it does not look as if it were known. */
export const roughly = (cents: number) => Math.round(cents / 1000) * 1000;

/** Shares of a whole in full percent that add up to 100: what rounding leaves over goes to the largest rests. */
export function percents(parts: number[]): number[] {
  const whole = parts.reduce((sum, part) => sum + part, 0);
  if (whole <= 0) return parts.map(() => 0);
  const exact = parts.map((part) => (100 * part) / whole);
  const missing = 100 - exact.reduce((sum, value) => sum + Math.floor(value), 0);
  const favoured = exact.map((value, index) => ({ index, rest: value % 1 })).sort((a, b) => b.rest - a.rest).slice(0, missing).map(({ index }) => index);
  return exact.map((value, index) => Math.floor(value) + (favoured.includes(index) ? 1 : 0));
}

/** An amount in whole euros that is not zero. */
export const isWorthSaying = (cents: number | null): cents is number => cents !== null && Math.abs(cents) >= 50;
