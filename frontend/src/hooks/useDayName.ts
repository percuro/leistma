import { useCallback } from 'react';
import { addDays } from '../lib/dates';
import { useT } from '../i18n';
import { useFormat } from './useFormat';
import { useSession } from './useSession';

/** "Today", "Yesterday", "Monday 21 December", with the year when it is another one. */
export function useDayName(): (day: string) => string {
  const m = useT().money;
  const format = useFormat();
  const { today } = useSession();
  return useCallback(
    (day) => {
      if (day === today) return m.today;
      if (day === addDays(today, -1)) return m.yesterday;
      return day.slice(0, 4) === today.slice(0, 4) ? format.long(day) : format.longYear(day);
    },
    [m, format, today],
  );
}
