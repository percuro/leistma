import { useState, type FormEvent } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useFeedback } from '../../components/feedback-context';
import { queryState } from '../../components/queryState';
import { useFormat } from '../../hooks/useFormat';
import { SHARING_KEY, useSharing } from '../../hooks/useSharing';
import { useT } from '../../i18n';
import { apiFetch, errorText } from '../../lib/api';
import type { Sharing, SharingGroup } from '../../lib/types';

/** The groups in teilma a booking can be shared in: each one with a key that may enter expenses there, nothing else. */
export function SharingGroups() {
  const k = useT().sharing;
  const f = useFormat();
  const { confirm, toast } = useFeedback();
  const queryClient = useQueryClient();
  const groups = useSharing();
  const [adding, setAdding] = useState(false);
  const remove = useMutation({
    mutationFn: ({ id }: SharingGroup) => apiFetch<void>(`/v1/sharing/groups/${id}`, { method: 'DELETE' }),
    onSuccess: (_, group) => {
      toast(k.removed(group.group_name));
      return queryClient.invalidateQueries({ queryKey: SHARING_KEY });
    },
  });
  const ask = async (group: SharingGroup) => {
    if (await confirm(k.removeConfirm(group.group_name), { confirmLabel: k.remove, danger: true })) remove.mutate(group);
  };
  const waiting = queryState([groups], !!groups.data);
  if (waiting) return waiting;
  const none = groups.data!.length === 0;
  return (
    <>
      {!none && (
        <ul className="list">
          {groups.data!.map((group) => (
            <li key={group.id} className="row wrap">
              <span className="main">
                <span className="title">{group.group_name}</span>
                <span className="meta">
                  {group.readable
                    ? [k.pays(group.payer_name), group.expires_at && k.until(f.date(group.expires_at))].filter(Boolean).join(' · ')
                    : k.unreadable}
                </span>
              </span>
              <button type="button" className="button small" aria-label={k.removeNamed(group.group_name)} disabled={remove.isPending} onClick={() => void ask(group)}>{k.remove}</button>
            </li>
          ))}
        </ul>
      )}
      {remove.isError && <p className="error" role="alert">{errorText(remove.error)}</p>}
      {none || adding
        ? <NewGroup onDone={() => setAdding(false)} onCancel={none ? undefined : () => setAdding(false)} />
        : <button type="button" className="button wide" onClick={() => setAdding(true)}>{k.add}</button>}
    </>
  );
}

function NewGroup({ onDone, onCancel }: { onDone: () => void; onCancel?: () => void }) {
  const t = useT();
  const k = t.sharing;
  const { toast } = useFeedback();
  const queryClient = useQueryClient();
  const [key, setKey] = useState('');
  const connect = useMutation({
    mutationFn: () => apiFetch<Sharing>('/v1/sharing/groups', { method: 'POST', body: JSON.stringify({ key: key.trim() }) }),
    onSuccess: (sharing) => {
      queryClient.setQueryData(SHARING_KEY, sharing);
      toast(k.connected);
      setKey('');
      onDone();
    },
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    connect.mutate();
  };
  return (
    <form className={onCancel ? 'aside form' : 'form'} onSubmit={submit}>
      <p className="m-0">{k.howTo}</p>
      <label className="field">
        <span>{k.key}</span>
        {/* The form came in place of the button that was tapped: the field takes over its focus */}
        <input type="password" value={key} onChange={(event) => setKey(event.target.value)} placeholder="ak_…" autoFocus={!!onCancel}
          autoComplete="off" spellCheck={false} required maxLength={200} />
      </label>
      {connect.isError && <p className="error m-0" role="alert">{errorText(connect.error)}</p>}
      <div className="button-row">
        <button type="submit" className="button primary" disabled={connect.isPending || key.trim().length < 8}>{k.connect}</button>
        {onCancel && <button type="button" className="button quiet" onClick={onCancel}>{t.common.cancel}</button>}
      </div>
      <p className="hint m-0">{k.stored}</p>
    </form>
  );
}
