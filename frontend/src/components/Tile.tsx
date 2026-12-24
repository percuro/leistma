import type { CSSProperties, ReactNode } from 'react';
import { Link } from 'react-router-dom';

interface TileProps {
  title: string;
  icon: ReactNode;
  /** The page with the details; the whole tile opens it … */
  to?: string;
  /** … or a sheet of this page does */
  onOpen?: () => void;
  /** The name of that link or button: "Fixkosten diesen Monat: zur Liste" */
  opens?: string;
  /** The place in the row of tiles that rise one after the other */
  order: number;
  className?: string;
  children: ReactNode;
}

/** One thing at a glance: a number or a sentence first, its instrument beside it. */
export function Tile({ title, icon, to, onOpen, opens, order, className = '', children }: TileProps) {
  return (
    <section className={`tile ${className}`.trim()} style={{ '--n': order } as CSSProperties} aria-label={title}>
      <h2 className="tile-head">{icon}{title}</h2>
      {children}
      {to && <Link className="cover" to={to} aria-label={opens ?? title} viewTransition />}
      {onOpen && <button type="button" className="cover" onClick={onOpen} aria-label={opens ?? title} />}
    </section>
  );
}
