import { useFormat } from '../../hooks/useFormat';
import { useT } from '../../i18n';
import { roughly } from '../../lib/rounding';
import type { PensionAge } from '../../lib/types';

export const highestOf = (at: PensionAge) => Math.max(at.low_cents, at.high_cents);

/** Amounts of a projection, to ten euros: more would look as if somebody knew. */
export function usePensionWords() {
  const p = useT().pension;
  const format = useFormat();
  const about = (cents: number) => format.euros(roughly(cents));
  /** "2.200 bis 2.630 €", or one amount if there is nothing between them */
  const between = (low: number, high: number) => {
    const [from, to] = [low, high].map(roughly).sort((a, b) => a - b);
    return from === to ? p.about(format.euros(from)) : p.between(format.number(from / 100), format.number(to / 100));
  };
  const answer = (at: PensionAge) => {
    const age = String(at.age);
    const lacks = (cents: number) => Math.max(1000, (at.need_cents ?? 0) - cents);
    if (at.verdict === 'enough') return p.enough(age);
    if (at.verdict === 'tight') return p.tight(age, p.about(about(lacks(at.low_cents))));
    if (at.verdict === 'short') return p.short(age, between(lacks(at.high_cents), lacks(at.low_cents)));
    return p.open(age, between(at.low_cents, at.high_cents));
  };
  return { about, between, answer };
}
