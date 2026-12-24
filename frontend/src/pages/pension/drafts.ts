import type { Language } from '../../lib/format';
import { readCents, writeCents } from '../../lib/money';
import { PERCENT, readScaled, writeScaled } from '../../lib/numbers';
import type { Provision, ProvisionKind, ProvisionValues, Scenario, ScenarioKind, ScenarioValues } from '../../lib/types';

/** An empty field is 0; undefined for what is no amount. */
const orZero = (text: string): number | undefined => (text.trim() ? (readCents(text) ?? undefined) : 0);
/** An empty field is "not known"; no amount here can be less than nothing. */
export function orNull(text: string): number | null | undefined {
  const cents = orZero(text);
  return text.trim() ? cents && Math.abs(cents) : null;
}
const amount = (text: string) => orNull(text) ?? orZero(text);
export const written = (cents: number | null, lang: Language) => (cents ? writeCents(cents, lang) : '');
const known = <Values extends object>(values: { [Key in keyof Values]: Values[Key] | undefined }): Values | null =>
  Object.values(values).includes(undefined) ? null : (values as Values);

// ---------- Contracts ----------

export const PROVISION_KINDS: ProvisionKind[] = ['company', 'riester', 'savings_plan', 'basis', 'private', 'civil_service', 'other'];

/** What a letter names in euros of today, or of the day the payment starts */
export const isOfToday = (kind: ProvisionKind) => kind === 'civil_service' || kind === 'other';
/** Nobody has a balance for these, only an amount a month */
export const hasBalance = (kind: ProvisionKind) => !isOfToday(kind);

/** What the form holds: as it is typed. */
export interface ProvisionDraft {
  kind: ProvisionKind;
  name: string;
  from: string;
  /** The amount a month is known, or what is in the contract */
  by: 'amount' | 'balance';
  amount: string;
  increase: string;
  capital: string;
  monthly: string;
  stated: string;
}

export const newProvision: ProvisionDraft = { kind: 'company', name: '', from: '67', by: 'amount', amount: '', increase: '', capital: '', monthly: '', stated: '' };

export const provisionDraft = (provision: Provision, lang: Language): ProvisionDraft => ({
  kind: provision.kind,
  name: provision.name,
  from: String(provision.from_age),
  by: provision.amount_cents === null ? 'balance' : 'amount',
  amount: written(provision.amount_cents, lang),
  increase: provision.increase_bp ? writeScaled(provision.increase_bp, PERCENT, lang) : '',
  capital: written(provision.capital_cents, lang),
  monthly: written(provision.monthly_cents, lang),
  stated: provision.stated_year ? String(provision.stated_year) : '',
});

/** What the server gets; `fallback` is the name of a contract nobody named. Null while something cannot be read. */
export function provisionValues(draft: ProvisionDraft, fallback: string): ProvisionValues | null {
  const byAmount = draft.by === 'amount' || !hasBalance(draft.kind);
  return known<ProvisionValues>({
    name: draft.name.trim() || fallback,
    kind: draft.kind,
    from_age: Number(draft.from),
    // What belongs to the other way of saying it is not kept
    amount_cents: byAmount ? (orNull(draft.amount) ?? undefined) : null,
    increase_bp: byAmount && draft.increase.trim() && !isOfToday(draft.kind) ? (readScaled(draft.increase, PERCENT) ?? undefined) : 0,
    capital_cents: byAmount ? 0 : amount(draft.capital),
    monthly_cents: byAmount ? 0 : amount(draft.monthly),
    stated_year: draft.stated ? Number(draft.stated) : null,
  });
}

// ---------- What if ----------

export const SCENARIO_KINDS: ScenarioKind[] = ['part_time', 'parental_leave', 'house'];

export interface ScenarioDraft {
  kind: ScenarioKind;
  from: string;
  months: string;
  income: string;
  credited: boolean;
  /** Typed as "so much less" */
  less: string;
  equity: string;
  relief: string;
  active: boolean;
}

export const newScenario = (kind: ScenarioKind, year: number): ScenarioDraft => ({
  kind, from: String(year), months: kind === 'part_time' ? '36' : '12', income: '50', credited: true, less: '', equity: '', relief: '', active: false,
});

export const scenarioDraft = (scenario: Scenario, lang: Language): ScenarioDraft => ({
  kind: scenario.kind,
  from: String(scenario.from_year),
  months: scenario.months ? String(scenario.months) : '',
  income: String(scenario.income_percent),
  credited: scenario.is_credited,
  less: written(-scenario.saving_change_cents, lang),
  equity: written(scenario.equity_cents, lang),
  relief: written(scenario.relief_cents, lang),
  active: scenario.is_active,
});

export function scenarioValues(draft: ScenarioDraft): ScenarioValues | null {
  const less = orZero(draft.less);
  const isHouse = draft.kind === 'house';
  return known<ScenarioValues>({
    kind: draft.kind,
    from_year: Number(draft.from),
    months: isHouse ? 0 : Number(draft.months),
    income_percent: draft.kind === 'part_time' ? Number(draft.income) : 50,
    is_credited: draft.credited,
    // Not "-0"
    saving_change_cents: less === undefined ? undefined : 0 - less,
    equity_cents: isHouse ? amount(draft.equity) : 0,
    relief_cents: isHouse ? amount(draft.relief) : 0,
    is_active: draft.active,
  });
}

/** "2019, 2022" as years; null for anything else. */
export function readYears(text: string): number[] | null {
  const parts = text.split(/[\s,;]+/).filter(Boolean);
  return parts.every((part) => /^(19|20)\d\d$/.test(part)) ? parts.map(Number).sort((a, b) => a - b) : null;
}

/** Only what is different now, so that nothing is fixed that was a default until then. */
export function changesOf<Values extends object>(before: Values, after: Values): Partial<Values> {
  const same = (key: keyof Values) => JSON.stringify(before[key]) === JSON.stringify(after[key]);
  return Object.fromEntries(Object.entries(after).filter(([key]) => !same(key as keyof Values))) as Partial<Values>;
}
