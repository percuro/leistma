import { describe, expect, it } from 'vitest';
import { CONTRACT, GIRO, SAVINGS } from '../../test/money';
import { changesOf, draftOf, isJoint, newDraft, valuesOf } from './contract-draft';

describe('a contract in the form', () => {
  it('leaves to leistma what nobody decided', () => {
    const draft = { ...newDraft(1, '2027-01-02'), name: ' Strom ', amount: '89,50' };
    expect(valuesOf(draft)).toMatchObject({ name: 'Strom', amount_cents: -8950, category: null, is_payday: null, is_joint: null, term_ends_on: null, notice_count: null });
    expect(valuesOf({ ...draft, direction: 'in' })?.amount_cents).toBe(8950);
    expect(valuesOf({ ...draft, amount: 'viel' })).toBeNull();
  });

  it('sends only what has changed', () => {
    const draft = draftOf(CONTRACT, 'de');
    expect(changesOf(draft, draft)).toEqual({});
    expect(changesOf(draft, { ...draft, notice: '3', renews: 12 })).toEqual({ notice_count: 3, renews_months: 12 });
    expect(changesOf(draft, { ...draft, amount: '46,99' })).toEqual({ amount_cents: -4699 });
  });

  it('follows the account until somebody decides who carries it', () => {
    const draft = newDraft(GIRO.id, '2027-01-02');
    expect(isJoint(draft, [GIRO, SAVINGS])).toBe(true);
    expect(isJoint({ ...draft, account: SAVINGS.id }, [GIRO, SAVINGS])).toBe(false);
    expect(isJoint({ ...draft, joint: false }, [GIRO, SAVINGS])).toBe(false);
  });
});
