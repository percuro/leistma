import { useT } from '../i18n';

export function BookingsPage() {
  const t = useT();
  return (
    <>
      <div className="page-head"><h1>{t.nav.bookings}</h1></div>
      <p className="subtle">{t.common.soon}</p>
    </>
  );
}
