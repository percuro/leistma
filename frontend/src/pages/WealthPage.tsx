import { useT } from '../i18n';

export function WealthPage() {
  const t = useT();
  return (
    <>
      <div className="page-head"><h1>{t.nav.wealth}</h1></div>
      <p className="subtle">{t.common.soon}</p>
    </>
  );
}
