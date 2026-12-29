import type { Language } from '../../lib/format';
import { readCents, writeCents } from '../../lib/money';
import type { Contract, ContractValues, Every, MoneyAccount, NoticeUnit, Reserve } from '../../lib/types';

/** What the form holds: as it is typed, and null where leistma decides. */
export interface ContractDraft {
  direction: 'out' | 'in';
  amount: string;
  name: string;
  every: Every;
  due: string;
  account: number;
  category: string;
  payday: boolean | null;
  joint: boolean | null;
  reserve: Reserve;
  termEnds: string;
  notice: string;
  noticeUnit: NoticeUnit;
  renews: number;
  note: string;
}

export const newDraft = (account: number, due: string): ContractDraft => ({
  direction: 'out', amount: '', name: '', every: 1, due, account, category: '', payday: null, joint: null, reserve: 'account',
  termEnds: '', notice: '', noticeUnit: 'months', renews: 0, note: '',
});

export const draftOf = (contract: Contract, lang: Language): ContractDraft => ({
  direction: contract.amount_cents < 0 ? 'out' : 'in',
  amount: writeCents(Math.abs(contract.amount_cents), lang),
  name: contract.name,
  every: contract.every_months,
  due: contract.due_on,
  account: contract.account_id,
  category: contract.category_chosen ? contract.category ?? '' : '',
  payday: contract.is_payday,
  joint: contract.is_joint,
  reserve: contract.reserve,
  termEnds: contract.term_ends_on ?? '',
  notice: contract.notice_count ? String(contract.notice_count) : '',
  noticeUnit: contract.notice_unit,
  renews: contract.renews_months,
  note: contract.note,
});

export const isJoint = (draft: ContractDraft, accounts: MoneyAccount[]) =>
  draft.joint ?? accounts.find((account) => account.id === draft.account)?.visibility === 'shared';

/** Something in the second stage of the form was decided differently from what leistma would do by itself. */
export const differs = (draft: ContractDraft, accounts: MoneyAccount[]) => {
  const own = !!(draft.category || draft.note);
  if (draft.every === 0 || draft.direction === 'in') return own;
  return own || (draft.every > 1 && draft.reserve !== 'account') || isJoint(draft, accounts) !== isJoint({ ...draft, joint: null }, accounts)
    || !!(draft.termEnds || draft.notice || draft.renews);
};

/** What the server gets; null when the amount is none. */
export function valuesOf(draft: ContractDraft): Omit<ContractValues, 'ends_on'> | null {
  const cents = readCents(draft.amount);
  if (cents === null) return null;
  return {
    account_id: draft.account,
    name: draft.name.trim(),
    amount_cents: draft.direction === 'out' ? -Math.abs(cents) : Math.abs(cents),
    every_months: draft.every,
    due_on: draft.due,
    category: draft.category || null,
    is_payday: draft.payday,
    is_joint: draft.joint,
    reserve: draft.reserve,
    term_ends_on: draft.termEnds || null,
    notice_count: draft.notice ? Number(draft.notice) : null,
    notice_unit: draft.noticeUnit,
    renews_months: draft.renews,
    note: draft.note.trim(),
  };
}

/** Only what is different: a value that is sent counts as decided by a person from then on. */
export function changesOf(before: ContractDraft, after: ContractDraft): Partial<ContractValues> | null {
  const [old, now] = [valuesOf(before), valuesOf(after)];
  if (!old || !now) return null;
  return Object.fromEntries(Object.entries(now).filter(([key, value]) => old[key as keyof typeof old] !== value));
}
