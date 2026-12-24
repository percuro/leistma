import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useFeedback } from '../../components/feedback-context';
import { queryState } from '../../components/queryState';
import { useMeta } from '../../hooks/useMeta';
import { NOTIFICATIONS_KEY, useNotifications } from '../../hooks/useNotifications';
import { useI18n, useT } from '../../i18n';
import { apiFetch, errorText } from '../../lib/api';
import { PushError, pushSupport, subscribe, unsubscribe } from '../../lib/push';
import type { NotificationsState, NotifySettings } from '../../lib/types';

/** Push notifications: on this device, and which ones (for every device of the account). */
export function Notifications() {
  const t = useT();
  const n = t.notifications;
  const { lang } = useI18n();
  const { toast } = useFeedback();
  const queryClient = useQueryClient();
  const vapidKey = useMeta().data?.vapid_public_key ?? null;
  const state = useNotifications();
  const support = pushSupport();
  const [problem, setProblem] = useState('');
  const describe = (error: unknown) =>
    error instanceof PushError ? (error.reason === 'denied' ? n.blocked : n.noWorker) : errorText(error);

  const toggle = useMutation({
    mutationFn: async (on: boolean): Promise<NotificationsState | null> => {
      if (on) return subscribe(vapidKey!, lang);
      await unsubscribe();
      return null;
    },
    onMutate: () => setProblem(''),
    onSuccess: (data, on) => {
      if (data) queryClient.setQueryData(NOTIFICATIONS_KEY, data);
      else void queryClient.invalidateQueries({ queryKey: NOTIFICATIONS_KEY });
      toast(on ? n.on : n.off);
    },
    onError: (error) => setProblem(describe(error)),
  });
  // The switch moves at once; a refusal puts it back
  const save = useMutation({
    mutationFn: (settings: NotifySettings) =>
      apiFetch<NotificationsState>('/v1/account/notifications', { method: 'PUT', body: JSON.stringify(settings) }),
    onMutate: (settings) => {
      setProblem('');
      const before = queryClient.getQueryData<NotificationsState>(NOTIFICATIONS_KEY);
      if (before) queryClient.setQueryData(NOTIFICATIONS_KEY, { ...before, settings });
      return { before };
    },
    onSuccess: (data) => {
      queryClient.setQueryData(NOTIFICATIONS_KEY, data);
      toast(n.saved);
    },
    onError: (error, _settings, context) => {
      if (context?.before) queryClient.setQueryData(NOTIFICATIONS_KEY, context.before);
      setProblem(describe(error));
    },
  });
  const test = useMutation({
    mutationFn: () => apiFetch<void>('/v1/account/push-test', { method: 'POST' }),
    onSuccess: () => toast(n.testSent),
    onError: (error) => setProblem(describe(error)),
  });

  const data = state.data;
  if (!data) return queryState([state], false);
  const others = data.devices - (data.this_device ? 1 : 0);
  const blocked = support === 'supported' && Notification.permission === 'denied';
  return (
    <div className="form">
      {support === 'supported' ? (
        <label className="check">
          <input type="checkbox" checked={data.this_device} disabled={toggle.isPending} onChange={(e) => toggle.mutate(e.target.checked)} />
          <span>{n.thisDevice}<span className="hint">{n.thisDeviceHint}</span></span>
        </label>
      ) : (
        <p className="notice m-0">{support === 'install-first' ? n.installFirst : n.unsupported}</p>
      )}
      {blocked && !data.this_device && <p className="notice m-0">{n.blocked}</p>}
      {others > 0 && <p className="subtle small m-0">{n.otherDevices(others)}</p>}
      {problem && <p className="error m-0" role="alert">{problem}</p>}
      {(data.this_device || others > 0) && (
        <Reminders settings={data.settings} onChange={(settings, done) => save.mutate(settings, { onSettled: done })} />
      )}
      {data.this_device && <button type="button" className="button" onClick={() => test.mutate()} disabled={test.isPending}>{n.test}</button>}
    </div>
  );
}

const HOURS = Array.from({ length: 24 }, (_, hour) => hour);

interface RemindersProps {
  settings: NotifySettings;
  onChange: (settings: NotifySettings, done: () => void) => void;
}

/** Which reminders, and when. */
function Reminders({ settings: saved, onChange }: RemindersProps) {
  const n = useT().notifications;
  // What was just chosen shows at once, until the server has answered
  const [chosen, setChosen] = useState<NotifySettings | null>(null);
  const settings = chosen ?? saved;
  const change = (next: NotifySettings) => {
    setChosen(next);
    onChange(next, () => setChosen(null));
  };
  const check = (key: 'cancel' | 'low' | 'file', label: string, hint?: string) => (
    <label className="check">
      <input type="checkbox" checked={settings[key]} onChange={(e) => change({ ...settings, [key]: e.target.checked })} />
      <span>{label}{hint && <span className="hint">{hint}</span>}</span>
    </label>
  );
  return (
    <fieldset className="plain form aside">
      <legend className="sr-only">{n.which}</legend>
      <h3 aria-hidden="true">{n.which}</h3>
      <p className="subtle small m-0">{n.whichHint}</p>
      <label className="field">
        <span>{n.time}</span>
        <select value={settings.hour} onChange={(e) => change({ ...settings, hour: Number(e.target.value) })}>
          {HOURS.map((h) => <option key={h} value={h}>{n.hour(h)}</option>)}
        </select>
      </label>
      {check('cancel', n.cancel, n.cancelHint)}
      {check('low', n.low)}
      {check('file', n.file)}
      <p className="subtle small m-0">{n.noAmounts}</p>
    </fieldset>
  );
}
