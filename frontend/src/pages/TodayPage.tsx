import { useT } from '../i18n';

export function TodayPage() {
  const t = useT();
  return (
    <>
      <div className="page-head"><h1>{t.nav.today}</h1></div>
      <p className="subtle">{t.common.soon}</p>
    </>
  );
}
