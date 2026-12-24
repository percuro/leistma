import type { CSSProperties, ReactNode } from 'react';
import { SettingRow } from '../../components/SettingRow';

interface LineProps {
  icon: ReactNode;
  title: string;
  value?: ReactNode;
  badge?: ReactNode;
  /** Without it, there is nothing to change here */
  onOpen?: () => void;
  /** In a legend: how the part is drawn */
  mark?: { className: string; style?: CSSProperties };
}

/** A row that opens a sheet for the person it belongs to, and only says something to everybody else. */
export function Line({ icon, title, value, badge, onOpen, mark }: LineProps) {
  if (onOpen) return <SettingRow icon={icon} title={title} value={value} badge={badge} onOpen={onOpen} />;
  return (
    <li>
      <div className="row">
        <span className={mark?.className ?? 'row-icon'} style={mark?.style}>{icon}</span>
        <span className="main">
          <span className="title">{title}</span>
          {value && <span className="meta">{value}</span>}
        </span>
        {badge}
      </div>
    </li>
  );
}
