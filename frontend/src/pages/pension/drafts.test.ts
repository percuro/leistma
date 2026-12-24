import { describe, expect, it } from 'vitest';
import { MINE, PENSION } from '../../test/money';
import { changesOf, newProvision, newScenario, orNull, provisionDraft, provisionValues, readYears, scenarioDraft, scenarioValues } from './drafts';

describe('provisionValues', () => {
  it('keeps a contract as it was when nothing is changed', () => {
    const { id, ...values } = MINE.provisions[0];
    expect(id).toBe(5);
    expect(provisionValues(provisionDraft(MINE.provisions[0], 'de'), 'Betriebsrente')).toEqual(values);
  });

  it('sends only what belongs to the chosen way of saying it', () => {
    const draft = { ...newProvision, kind: 'riester' as const, amount: '120', increase: '1', capital: '8.000', monthly: '100' };
    expect(provisionValues(draft, 'Riester-Vertrag')).toMatchObject({ name: 'Riester-Vertrag', amount_cents: 12000, increase_bp: 100, capital_cents: 0, monthly_cents: 0 });
    expect(provisionValues({ ...draft, by: 'balance' }, 'Riester-Vertrag')).toMatchObject({ amount_cents: null, increase_bp: 0, capital_cents: 800000, monthly_cents: 10000 });
    // A civil servant's pension has no balance, whatever was chosen before
    expect(provisionValues({ ...draft, kind: 'civil_service', by: 'balance' }, 'Pension')).toMatchObject({ amount_cents: 12000, increase_bp: 0 });
  });

  it('is nothing while an amount is missing or cannot be read', () => {
    expect(provisionValues(newProvision, 'x')).toBeNull();
    expect(provisionValues({ ...newProvision, amount: 'viel' }, 'x')).toBeNull();
    expect(provisionValues({ ...newProvision, amount: '100', increase: 'viel' }, 'x')).toBeNull();
  });
});

describe('scenarioValues', () => {
  it('keeps a scenario as it was when nothing is changed', () => {
    const { id, is_over: over, effects, ...values } = PENSION.scenarios[0];
    expect([id, over, effects.length]).toEqual([3, false, 2]);
    expect(scenarioValues(scenarioDraft(PENSION.scenarios[0], 'de'))).toEqual(values);
  });

  it('turns "so much less" into a change, and a minus into more', () => {
    const draft = newScenario('parental_leave', 2028);
    expect(scenarioValues({ ...draft, less: '250' })).toMatchObject({ from_year: 2028, months: 12, saving_change_cents: -25000 });
    expect(scenarioValues({ ...draft, less: '-50' })).toMatchObject({ saving_change_cents: 5000 });
    expect(Object.is(scenarioValues(draft)?.saving_change_cents, 0)).toBe(true);
    expect(scenarioValues({ ...draft, less: 'viel' })).toBeNull();
  });

  it('keeps money for a home to a home', () => {
    const draft = { ...newScenario('house', 2030), equity: '60.000', relief: '900' };
    expect(scenarioValues(draft)).toMatchObject({ months: 0, equity_cents: 6000000, relief_cents: 90000 });
    expect(scenarioValues({ ...draft, kind: 'part_time' })).toMatchObject({ equity_cents: 0, relief_cents: 0 });
  });
});

it('reads years of birth in any order', () => {
  expect(readYears('2022, 2019')).toEqual([2019, 2022]);
  expect(readYears('')).toEqual([]);
  expect(readYears('19, 22')).toBeNull();
});

it('tells an empty field from one that cannot be read', () => {
  expect([orNull(''), orNull('0'), orNull('-20'), orNull('viel')]).toEqual([null, 0, 2000, undefined]);
});

it('sends only what is different', () => {
  expect(changesOf({ a: 1, b: [1, 2], c: null as number | null }, { a: 1, b: [1, 3], c: 0 })).toEqual({ b: [1, 3], c: 0 });
});
