import { useT } from '../i18n';

export function PensionPage() {
  const t = useT();
  return (
    <>
      <div className="page-head"><h1>{t.nav.pension}</h1></div>
      <p className="subtle">{t.common.soon}</p>
    </>
  );
}
