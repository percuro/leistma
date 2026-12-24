import { useT } from '../../i18n';

export type Direction = 'out' | 'in';

/** A word instead of a minus: the number keypad of a phone has none. */
export function DirectionChoice({ value, onChange }: { value: Direction; onChange: (direction: Direction) => void }) {
  const b = useT().bookings;
  return (
    <div className="chips" role="group" aria-label={b.direction}>
      {(['out', 'in'] as const).map((direction) => (
        <button key={direction} type="button" className="chip" aria-pressed={direction === value} onClick={() => onChange(direction)}>{b[direction]}</button>
      ))}
    </div>
  );
}
