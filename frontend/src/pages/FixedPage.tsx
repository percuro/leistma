import { useT } from '../i18n';

export function FixedPage() {
  const t = useT();
  return (
    <>
      <div className="page-head"><h1>{t.nav.fixed}</h1></div>
      <p className="subtle">{t.common.soon}</p>
    </>
  );
}
