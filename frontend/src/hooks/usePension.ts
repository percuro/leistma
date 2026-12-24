import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from '../lib/api';
import type { Pension, PensionProfile, PensionRates } from '../lib/types';
import { MONEY } from './useMoney';

/** Below the key of everything about money: savings and the hint for what is needed come from there. */
export const pensionKey = (person: number) => [MONEY, 'pension', person] as const;

export const usePension = (person: number) =>
  useQuery({ queryKey: pensionKey(person), queryFn: () => apiFetch<Pension>(`/v1/pension?person_id=${person}`) });

/** What is left out stays; null is "not known", and for a rate the default. */
export type ProfileChange = Partial<Omit<PensionProfile, 'need_hint_cents' | 'unknown' | 'savings_cents'>> & { [Rate in keyof PensionRates]?: number | null } & {
  last_age?: number | null;
};

/** A change to one's own; the server answers with everything worked out anew. */
export function usePensionChange<Value = void>(change: (value: Value) => Promise<Pension>, onDone?: (pension: Pension) => void) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: change,
    onSuccess: (pension) => {
      client.setQueryData(pensionKey(pension.person_id), pension);
      onDone?.(pension);
    },
  });
}

const send = (method: string, path: string, body?: unknown) =>
  apiFetch<Pension>(`/v1/pension/${path}`, { method, body: body === undefined ? undefined : JSON.stringify(body) });

export const changeProfile = (values: ProfileChange) => send('PATCH', 'profile', values);

/** A new entry, or one that is there already: the whole of it either way. */
export const writeEntry = (kind: 'provisions' | 'scenarios', id: number | null, values: unknown) =>
  id === null ? send('POST', kind, values) : send('PUT', `${kind}/${id}`, values);

export const removeEntry = (kind: 'provisions' | 'scenarios' | 'statements', id: number) => send('DELETE', `${kind}/${id}`);

export const writeLetter = (values: unknown) => send('PUT', 'statements', values);
