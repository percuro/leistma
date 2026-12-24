import { useFeedback } from '../components/feedback-context';
import { useT } from '../i18n';
import { apiFetch } from '../lib/api';
import { useCategories, useMoneyChange } from './useMoney';

interface Sorting {
  ids: number[];
  category: string;
}

/** Bookings into a category; the message says what else followed and leads back to the choice. */
export function useSortBookings(onDone: (sorting: Sorting) => void, onChangeAgain?: (ids: number[]) => void) {
  const b = useT().bookings;
  const { toast } = useFeedback();
  const { categories } = useCategories();
  return useMoneyChange(
    ({ ids, category }: Sorting) => apiFetch<{ also: number }>('/v1/bookings/sort', { method: 'POST', body: JSON.stringify({ booking_ids: ids, category }) }),
    ({ also }, sorting) => {
      onDone(sorting);
      toast(b.sorted(categories.nameOf(sorting.category), also), onChangeAgain && [{ label: b.change, onClick: () => onChangeAgain(sorting.ids) }]);
    },
  );
}
