import { useFormat } from '../../hooks/useFormat';
import { useT } from '../../i18n';
import { roughly } from '../../lib/rounding';
import type { Scenario, ScenarioValues } from '../../lib/types';

export function useScenarioWords() {
  const p = useT().pension;
  const format = useFormat();
  /** "drei Jahre mit 50 % Einkommen, ab 2028" */
  const describe = ({ kind, months, income_percent: percent, from_year: year }: ScenarioValues) => {
    if (kind === 'house') return p.houseWords(String(year));
    return kind === 'part_time' ? p.partTimeWords(p.lasts(months), String(percent), String(year)) : p.leaveWords(p.lasts(months), String(year));
  };
  /** "+120 €", "−60 €"; less than ten euros are none */
  const signed = (cents: number) => {
    const rounded = roughly(cents);
    return rounded ? `${rounded > 0 ? '+' : ''}${format.euros(rounded)}` : p.same;
  };
  /** If things go badly: the careful side is the one to plan with */
  const effect = ({ effects }: Scenario, age: number | undefined) => {
    const found = effects.find((one) => one.age === age);
    return found ? signed(found.low_cents) : '';
  };
  return { describe, signed, effect };
}
