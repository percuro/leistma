import { useCallback, useMemo } from 'react';
import { keepPreviousData, useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useT } from '../i18n';
import { apiFetch } from '../lib/api';
import type {
  BookingPage, Category, CategoryKind, Contracts, FileImport, ImportDetail, MoneyAccountDetail, MoneyAccounts, MonthGlance, Outlook, Overview, Review,
  SortingRule, Split, Wealth,
} from '../lib/types';

/** Everything about money stands below one key: a change can reach any of it. */
export const MONEY = 'money';
export const ACCOUNTS_KEY = [MONEY, 'accounts'] as const;
export const WEALTH_KEY = [MONEY, 'wealth'] as const;
export const REVIEW_KEY = [MONEY, 'review'] as const;
export const IMPORTS_KEY = [MONEY, 'imports'] as const;
export const CATEGORIES_KEY = [MONEY, 'categories'] as const;
export const RULES_KEY = [MONEY, 'rules'] as const;
export const OVERVIEW_KEY = [MONEY, 'overview'] as const;
export const OUTLOOK_KEY = [MONEY, 'outlook'] as const;
export const CONTRACTS_KEY = [MONEY, 'contracts'] as const;
export const SPLIT_KEY = [MONEY, 'split'] as const;
export const monthKey = (month: string) => [MONEY, 'month', month] as const;
export const accountKey = (id: number) => [MONEY, 'account', id] as const;
export const importKey = (id: number) => [MONEY, 'import', id] as const;
export const bookingsKey = (filter: BookingFilter) => [MONEY, 'bookings', filter] as const;

/** After every change: a category moves the review list, a file moves the balances and the months. */
export function useMoneyChanged() {
  const client = useQueryClient();
  return useCallback(() => client.invalidateQueries({ queryKey: [MONEY] }), [client]);
}

/** A change, then everything about money anew; `onDone` comes first, for example to close a sheet. */
export function useMoneyChange<Value = void, Result = unknown>(
  change: (value: Value) => Promise<Result>,
  onDone?: (result: Result, value: Value) => void,
) {
  const changed = useMoneyChanged();
  return useMutation({
    mutationFn: change,
    onSuccess: (result, value) => {
      onDone?.(result, value);
      void changed();
    },
  });
}

export const useAccounts = () => useQuery({ queryKey: ACCOUNTS_KEY, queryFn: () => apiFetch<MoneyAccounts>('/v1/accounts') });

export const useAccountDetail = (id: number, enabled: boolean) =>
  useQuery({ queryKey: accountKey(id), queryFn: () => apiFetch<MoneyAccountDetail>(`/v1/accounts/${id}`), enabled });

export const useWealth = () => useQuery({ queryKey: WEALTH_KEY, queryFn: () => apiFetch<Wealth>('/v1/accounts/wealth') });

export const useReview = () => useQuery({ queryKey: REVIEW_KEY, queryFn: () => apiFetch<Review>('/v1/bookings/review') });

export const useImports = () => useQuery({ queryKey: IMPORTS_KEY, queryFn: () => apiFetch<FileImport[]>('/v1/imports') });

export const useImport = (id: number) => useQuery({ queryKey: importKey(id), queryFn: () => apiFetch<ImportDetail>(`/v1/imports/${id}`) });

export const useRules = () => useQuery({ queryKey: RULES_KEY, queryFn: () => apiFetch<SortingRule[]>('/v1/rules') });

export const useOverview = () => useQuery({ queryKey: OVERVIEW_KEY, queryFn: () => apiFetch<Overview>('/v1/overview/today') });

export const useOutlook = () => useQuery({ queryKey: OUTLOOK_KEY, queryFn: () => apiFetch<Outlook>('/v1/outlook') });

export const useContracts = () => useQuery({ queryKey: CONTRACTS_KEY, queryFn: () => apiFetch<Contracts>('/v1/contracts') });

export const useSplit = () => useQuery({ queryKey: SPLIT_KEY, queryFn: () => apiFetch<Split>('/v1/split') });

export const useMonth = (month: string) =>
  useQuery({ queryKey: monthKey(month), queryFn: () => apiFetch<MonthGlance>(`/v1/bookings/month?month=${month}`), placeholderData: keepPreviousData });

export interface BookingFilter {
  account: string;
  /** A key, "none" for bookings without a category, or empty */
  category: string;
  /** "2026-12" */
  month: string;
  search: string;
}

export function useBookings(filter: BookingFilter) {
  return useInfiniteQuery({
    queryKey: bookingsKey(filter),
    queryFn: ({ pageParam }) => {
      const params = new URLSearchParams();
      const given = { account_id: filter.account, category: filter.category, month: filter.month, q: filter.search, before: pageParam };
      for (const [name, value] of Object.entries(given)) if (value) params.set(name, value);
      return apiFetch<BookingPage>(`/v1/bookings?${params}`);
    },
    initialPageParam: '',
    getNextPageParam: (page) => page.next,
  });
}

export interface Categories {
  all: Category[];
  /** Null means "not sorted yet" */
  nameOf: (key: string | null) => string;
  /** To choose from: without archived ones, by kind */
  choices: { kind: CategoryKind; categories: Category[] }[];
}

const KINDS: CategoryKind[] = ['expense', 'income', 'saving', 'transfer'];

export function useCategories() {
  const c = useT().categories;
  const query = useQuery({ queryKey: CATEGORIES_KEY, queryFn: () => apiFetch<Category[]>('/v1/categories') });
  const data = query.data;
  const categories = useMemo<Categories>(() => {
    const all = data ?? [];
    const own = new Map(all.map((category) => [category.key, category.name]));
    return {
      all,
      nameOf: (key) => (key === null ? c.none : (own.get(key) ?? c.names[key] ?? key)),
      choices: KINDS.map((kind) => ({ kind, categories: all.filter((category) => category.kind === kind && !category.archived) })),
    };
  }, [data, c]);
  return { query, categories };
}
