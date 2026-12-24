import { describe, expect, it } from 'vitest';
import { pensionKey } from '../hooks/usePension';
import { PENSION } from '../test/money';
import { render, text } from '../test/render';
import type { Pension } from '../lib/types';
import { PensionPage } from './PensionPage';

const page = (own: Partial<Pension> = {}, other: Partial<Pension> = {}, at = '/pension') =>
  render(<PensionPage />, [[pensionKey(1), { ...PENSION, ...own }], [pensionKey(2), { ...PENSION, person_id: 2, mine: null, ...other }]], { at });

const tight = PENSION.ages[2];

describe('PensionPage', () => {
  it('answers for the usual age, in the careful case first', () => {
    const shown = text(page());
    expect(shown).toContain('Mit 67 ist es knapp: Läuft es schlecht, fehlen rund 190 € im Monat.');
    expect(shown).toContain('2.210 bis 2.630 € netto im Monat, in heutiger Kaufkraft. Gerechnet mit 2.400 € Bedarf.');
    expect(shown).toMatch(/Gesetzliche Rente ab 67, ohne Abschlag 1\.810 €/);
    expect(shown).toMatch(/Erspartes und private Renten 90\.000 € am Anfang, aufgebraucht bis 95 300 €/);
    expect(shown).toMatch(/Wenn es gut läuft .*\+420 €/);
    // Nothing comes from there: it is not a row with a zero
    expect(shown).not.toContain('Geförderte Vorsorge');
  });

  it('starts with the age somebody wishes for', () => {
    expect(text(page({ wish_age: 63 }))).toContain('Mit 63 fehlen 250 bis 600 € im Monat.');
    expect(text(page({ wish_age: 70 }))).toContain('Mit 70 reicht es, auch wenn es schlecht läuft.');
    expect(text(page({ wish_age: 63 }))).toContain('ab 63, mit 14,4 % Abschlag');
  });

  it('has an answer without a need, and asks for it', () => {
    const shown = text(page({ need_cents: null, ages: [{ ...tight, need_cents: null, verdict: null }] }));
    expect(shown).toContain('Mit 67 sind es 2.210 bis 2.630 € im Monat.');
    expect(shown).toContain('Bedarf eintragen');
  });

  it('says what a scenario changes, and offers the others', () => {
    const shown = text(page());
    expect(shown).toMatch(/Kürzer arbeiten 3 Jahre mit 50 % Einkommen, ab 2028 −60 €/);
    expect(shown).toMatch(/Elternzeit Kindererziehung zählt bei der Rente mit durchrechnen/);
    expect(text(page({ scenarios: [{ ...PENSION.scenarios[0], is_active: true, effects: [{ age: 67, low_cents: -300, high_cents: 100 }] }] }))).toMatch(/ab 2028 · eingerechnet fast gleich/);
  });

  it('starts with the two things it needs', () => {
    const shown = text(page({ ages: [], scenarios: [], missing: ['statement'], mine: { ...PENSION.mine!, statements: [], compared: null } }));
    expect(shown).toMatch(/Dein Geburtstag erledigt Deine Renteninformation der Brief/);
    expect(shown).not.toContain('Was wäre, wenn');
  });

  it('shows the result of somebody who shares, and nothing to change', () => {
    const html = page({}, {}, '/pension?person=2');
    expect(text(html)).toContain('Mit 67 ist es knapp');
    expect(text(html)).not.toContain('Deine Vorsorge');
    expect(text(html)).not.toContain('durchrechnen');
    expect(html).toContain('aria-pressed="true">Sam');
  });

  it('says so when somebody does not share', () => {
    const shown = text(page({}, { is_shown: false, ages: [], scenarios: [], assumptions: null }, '/pension?person=2'));
    expect(shown).toContain('Sam teilt die eigene Vorsorge gerade nicht mit dir.');
    expect(shown).not.toContain('Womit gerechnet wird');
  });

  it('says when the rules are older than the year', () => {
    expect(text(page())).toContain('Stand 2026.');
    expect(text(page({ rules: { ...PENSION.rules, is_current: false } }))).toContain('Neuere kennt diese Fassung');
  });
});
