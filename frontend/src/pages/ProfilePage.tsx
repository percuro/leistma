import { useEffect, useState, type ReactNode } from 'react';
import { useMutation } from '@tanstack/react-query';
import { APP_NAME } from '../app/brand';
import { AppearanceChoice } from '../components/AppearanceChoice';
import { useFeedback } from '../components/feedback-context';
import {
  BellIcon, ContrastIcon, DevicesIcon, DownloadIcon, GlobeIcon, KeyIcon, LinkIcon, LockIcon, LogoutIcon, MailIcon, ShareIcon, ShieldIcon,
  SlidersIcon, TrashIcon, UserIcon,
} from '../components/Icons';
import { LegalLinks } from '../components/LegalLinks';
import { SettingGroup, SettingRow } from '../components/SettingRow';
import { Sheet } from '../components/Sheet';
import { useApiKeys } from '../hooks/useApiKeys';
import { useCallbackParams } from '../hooks/useCallbackParams';
import { useDevices } from '../hooks/useDevices';
import { useMeta } from '../hooks/useMeta';
import { useNotifications } from '../hooks/useNotifications';
import { useOidcLabel } from '../hooks/useOidcLabel';
import { useOpenSheet, useSheetAfterReturn } from '../hooks/useOpenSheet';
import { useSession } from '../hooks/useSession';
import { useSharing } from '../hooks/useSharing';
import { useSignedOut } from '../hooks/useSignedOut';
import { useT } from '../i18n';
import { apiFetch, apiUrl, errorText } from '../lib/api';
import { storedAppearance } from '../lib/appearance';
import { callbackErrorText } from '../lib/oidc';
import { ApiKeys } from './account/ApiKeys';
import { DeleteAccount } from './account/DeleteAccount';
import { Devices } from './account/Devices';
import { EmailForm } from './account/Email';
import { Notifications } from './account/Notifications';
import { PasswordForm } from './account/Password';
import { LanguageChoice, NameForm } from './account/Personal';
import { SharingGroups } from './account/SharingGroups';
import { ProviderLink } from './account/SignIn';
import { LatestEvent, OwnSecurityLog } from './SecurityLog';

/** Everything a person sets for themselves: rows with what is set, each part in a sheet of its own. */
export function ProfilePage() {
  const t = useT();
  const me = useSession();
  const [open, show] = useOpenSheet();
  // Back from the provider: #oidc=linked, #reauth=ok or #error=<code>
  const callback = useCallbackParams();
  const [problem, setProblem] = useState(() => callbackErrorText(callback.error));
  useSheetAfterReturn(open, show, !!(callback.oidc || callback.reauth || callback.error));
  const provider = useOidcLabel();
  const { toast } = useFeedback();
  useEffect(() => {
    if (callback.oidc === 'linked') toast(t.account.linked(provider));
    if (callback.reauth === 'ok') toast(t.account.reauthDone);
  }, [callback, provider, t, toast]);
  const close = () => {
    setProblem('');
    show(null);
  };
  const error = problem && <p className="error" role="alert">{problem}</p>;
  return (
    <>
      <h1>{t.profile.title}</h1>
      <p className="subtle">{t.profile.signedInAs(me.username)}</p>
      {!open && error}
      <div className="settings">
        <div>
          <Personal show={show} />
          <Connections show={show} />
        </div>
        <div>
          <Security show={show} />
          <Data show={show} />
        </div>
      </div>
      <p className="subtle version">{APP_NAME} {__APP_VERSION__}</p>
      <LegalLinks />
      {open && <OpenSheet name={open} error={error} onClose={close} />}
    </>
  );
}

interface GroupProps {
  show: (sheet: string) => void;
}

function Personal({ show }: GroupProps) {
  const p = useT().profile;
  const me = useSession();
  return (
    <SettingGroup title={p.personal}>
      <SettingRow icon={<UserIcon />} title={p.name} value={me.display_name} onOpen={() => show('name')} />
      <SettingRow icon={<GlobeIcon />} title={p.language} value={me.locale ? p.languages[me.locale] : p.languageAuto} onOpen={() => show('language')} />
      <SettingRow icon={<ContrastIcon />} title={p.appearance} value={p.appearances[storedAppearance()]} onOpen={() => show('appearance')} />
    </SettingGroup>
  );
}

function Connections({ show }: GroupProps) {
  const t = useT();
  const keys = useApiKeys().data;
  const n = t.notifications;
  const meta = useMeta().data;
  const push = !!meta?.vapid_public_key;
  const groups = useSharing().data;
  const notified = useNotifications().data;
  const said = notified && (notified.devices === 0 ? n.nowhere : !notified.this_device ? n.elsewhere : n.here);
  return (
    <SettingGroup title={t.profile.connections}>
      {push && <SettingRow icon={<BellIcon />} title={n.title} value={said} onOpen={() => show('notifications')} />}
      <SettingRow icon={<KeyIcon />} title={t.apiKeys.title} value={keys && t.apiKeys.count(keys.length)} onOpen={() => show('keys')} />
      {meta?.teilma_url && (
        <SettingRow icon={<ShareIcon />} title={t.sharing.title} value={groups && t.sharing.connections(groups.map((group) => group.group_name))} onOpen={() => show('teilma')} />
      )}
    </SettingGroup>
  );
}

function Security({ show }: GroupProps) {
  const t = useT();
  const a = t.account;
  const me = useSession();
  const meta = useMeta().data;
  const provider = useOidcLabel();
  const devices = useDevices().data;
  return (
    <SettingGroup title={t.profile.security}>
      {hasEmail(meta, me) && (
        <SettingRow icon={<MailIcon />} title={a.email} value={me.email_pending ? a.emailWaiting : (me.email ?? a.noEmail)} onOpen={() => show('email')} />
      )}
      {(meta?.oidc || me.oidc) && (
        <SettingRow icon={<LinkIcon />} title={a.signInWith(provider)} value={me.oidc ? a.isLinked(linkedAs(me)) : a.isNotLinked} onOpen={() => show('signin')} />
      )}
      {meta?.password_login !== false && (
        <SettingRow icon={<LockIcon />} title={a.passwordName} value={me.has_password === false ? a.noPassword(provider) : a.hasPassword} onOpen={() => show('password')} />
      )}
      <SettingRow icon={<DevicesIcon />} title={a.devicesName} value={devices && a.devicesCount(devices.length)} onOpen={() => show('devices')} />
      <SettingRow icon={<ShieldIcon />} title={t.security.ownName} value={<LatestEvent />} onOpen={() => show('log')} />
    </SettingGroup>
  );
}

function Data({ show }: GroupProps) {
  const t = useT();
  const a = t.account;
  const me = useSession();
  const { confirm, toast } = useFeedback();
  const signedOut = useSignedOut();
  const logout = useMutation({
    mutationFn: () => apiFetch<void>('/v1/auth/logout', { method: 'POST' }),
    onSuccess: signedOut,
    onError: (error) => toast(errorText(error)),
  });
  const ask = async () => {
    if (await confirm(t.auth.confirmLogout, { confirmLabel: t.auth.logout })) logout.mutate();
  };
  return (
    <SettingGroup title={t.profile.data}>
      <SettingRow icon={<DownloadIcon />} title={a.myData} value={a.myDataShort} onOpen={() => show('data')} />
      {me.role === 'admin' && <SettingRow icon={<SlidersIcon />} title={t.nav.admin} value={t.admin.short} to="/admin" />}
      <SettingRow icon={<LogoutIcon />} title={t.auth.logout} onAct={() => void ask()} disabled={logout.isPending} />
      <SettingRow icon={<TrashIcon />} title={a.deleteTitle} danger onOpen={() => show('delete')} />
    </SettingGroup>
  );
}

type Session = ReturnType<typeof useSession>;

/** Without e-mail on the instance an address is useless; an old one can still be removed. */
const hasEmail = (meta: ReturnType<typeof useMeta>['data'], me: Session) => !!(meta?.mail || me.email);

const linkedAs = (me: Session) => me.oidc?.email ?? me.oidc?.preferred_username ?? null;

/** The sheet of that name; nothing for a name that is unknown or not for this person. */
function OpenSheet({ name, error, onClose }: { name: string; error: ReactNode; onClose: () => void }) {
  const t = useT();
  const { profile: p, account: a } = t;
  const me = useSession();
  const meta = useMeta().data;
  const provider = useOidcLabel();
  const sheet = (row: string, title: string, children: ReactNode, more: { text?: string; fields?: boolean } = {}) => (
    <Sheet key={name} name={row} title={title} onClose={onClose} {...more}>{error}{children}</Sheet>
  );
  switch (name) {
    case 'name':
      return sheet(p.name, p.nameTitle, <NameForm onDone={onClose} />, { fields: true });
    case 'language':
      return sheet(p.language, p.languageTitle, <LanguageChoice />);
    case 'appearance':
      return sheet(p.appearance, p.appearanceTitle, <AppearanceChoice label={p.appearance} options={p.appearances} />, { text: p.appearanceHint });
    case 'notifications':
      if (!meta?.vapid_public_key) return null;
      return sheet(t.notifications.title, t.notifications.question, <Notifications />);
    case 'keys':
      return sheet(t.apiKeys.title, t.apiKeys.sheetTitle, <ApiKeys />, { text: t.apiKeys.intro });
    case 'teilma':
      if (!meta?.teilma_url) return null;
      return sheet(t.sharing.title, t.sharing.sheetTitle, <SharingGroups />, { text: t.sharing.intro });
    case 'email':
      if (!hasEmail(meta, me)) return null;
      return sheet(a.email, me.email ? a.emailCurrent(me.email) : a.emailNone, <EmailForm />, { text: a.emailHint });
    case 'signin':
      if (!meta?.oidc && !me.oidc) return null;
      return sheet(a.signInWith(provider), me.oidc ? a.linkedAs(provider, linkedAs(me)) : a.linkTitle(provider), <ProviderLink />, {
        text: me.oidc ? undefined : a.notLinked(provider),
      });
    case 'password':
      if (meta?.password_login === false) return null;
      return sheet(a.passwordName, me.has_password === false ? a.setPassword : a.password, <PasswordForm onDone={onClose} />, {
        text: me.has_password === false ? a.onlyProvider(provider) : undefined,
        fields: true,
      });
    case 'devices':
      return sheet(a.devicesName, a.devices, <Devices />);
    case 'log':
      return sheet(t.security.ownName, t.security.ownTitle, <OwnSecurityLog />, { text: t.security.ownIntro });
    case 'data':
      return sheet(a.myData, a.myDataTitle, <a className="button wide" href={apiUrl('/v1/account/export.json')} download>{a.download}</a>, { text: a.myDataHint });
    case 'delete':
      return sheet(a.deleteTitle, a.deleteQuestion, <DeleteAccount />, { text: a.deleteIntro });
    default:
      return null;
  }
}
