import { useMemo } from 'react';
import { useSearchParams } from 'react-router-dom';
import type { BookingFilter } from '../../hooks/useMoney';

const NAMES = ['account', 'category', 'month', 'search'] as const;

/**
 * Which bookings the list shows. It stands in the address (`?account=3&month=2026-12`): an account leads
 * here with its own, and "back" from another page finds the same list.
 */
export function useFilter(): [BookingFilter, (change: Partial<BookingFilter>, more?: { open: null }) => void] {
  const [params, setParams] = useSearchParams();
  const filter = useMemo(() => Object.fromEntries(NAMES.map((name) => [name, params.get(name) ?? ''])) as Record<(typeof NAMES)[number], string>, [params]);
  const change = (values: Partial<BookingFilter>, more?: { open: null }) =>
    setParams((before) => {
      const next = new URLSearchParams(before);
      for (const name of NAMES) {
        const value = values[name];
        if (value === undefined) continue;
        if (value) next.set(name, value);
        else next.delete(name);
      }
      if (more) next.delete('open');
      return next;
    }, { replace: true });
  return [filter, change];
}
