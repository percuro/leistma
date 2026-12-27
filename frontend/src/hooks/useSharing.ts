import { useQuery } from '@tanstack/react-query';
import { apiFetch } from '../lib/api';
import type { Sharing } from '../lib/types';
import { useMeta } from './useMeta';

export const SHARING_KEY = ['sharing'] as const;

/** The person's groups in teilma; asked for only where the operator has connected the two apps. */
export function useSharing() {
  const on = !!useMeta().data?.teilma_url;
  return useQuery({ queryKey: SHARING_KEY, queryFn: () => apiFetch<Sharing>('/v1/sharing'), select: ({ groups }) => groups, enabled: on });
}
