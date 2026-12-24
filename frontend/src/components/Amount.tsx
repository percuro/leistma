import { useFormat } from '../hooks/useFormat';

/** The amount of a single booking, to the cent. */
export function Amount({ cents }: { cents: number }) {
  return <span className="amt">{useFormat().amount(cents)}</span>;
}
