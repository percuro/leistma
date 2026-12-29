import { useFeedback } from '../../components/feedback-context';
import { FileIcon } from '../../components/MoneyIcons';
import { queryState } from '../../components/queryState';
import { SettingGroup, SettingRow } from '../../components/SettingRow';
import { Sheet } from '../../components/Sheet';
import { useFormat } from '../../hooks/useFormat';
import { useImport, useImports, useMoneyChange } from '../../hooks/useMoney';
import { useSession } from '../../hooks/useSession';
import { useT } from '../../i18n';
import { apiFetch, errorText } from '../../lib/api';
import type { FileImport } from '../../lib/types';
import { nameOf, type AccountsProps } from './account-names';

interface ImportsProps extends AccountsProps {
  show: (sheet: string) => void;
}

const LAST = 3;

/** The last files and whether the balance fits: this is where trust in the numbers comes from. */
export function LastImports({ accounts, show }: ImportsProps) {
  const f = useT().files;
  const imports = useImports();
  const waiting = queryState([imports], !!imports.data);
  const all = imports.data ?? [];
  // What was taken back is history: it stands with all the files, not here
  const files = all.filter((file) => !file.undone_at);
  return (
    <SettingGroup title={f.last}>
      {waiting ? <li className="panel">{waiting}</li> : files.slice(0, LAST).map((file) => <ImportItem key={file.id} file={file} accounts={accounts} show={show} />)}
      {!waiting && files.length === 0 && <li className="panel"><p>{f.none}</p><p className="sub">{f.noneText}</p></li>}
      {all.length > Math.min(files.length, LAST) && <SettingRow icon={<FileIcon />} title={f.allFiles} value={f.howMany(all.length)} onOpen={() => show('imports')} />}
    </SettingGroup>
  );
}

function ImportItem({ file, accounts, show }: ImportsProps & { file: FileImport }) {
  const { files: f } = useT();
  const format = useFormat();
  const { today } = useSession();
  return (
    <SettingRow
      icon={<FileIcon />} title={nameOf(accounts, file.account_id)} onOpen={() => show(`import-${file.id}`)}
      value={`${format.recent(file.created_at, today)} · ${f.counts.new(file.new)}`} badge={<BalanceBadge file={file} />}
    />
  );
}

function BalanceBadge({ file }: { file: FileImport }) {
  const f = useT().files;
  if (file.undone_at) return <span className="badge">{f.undone}</span>;
  const look = { ok: 'badge ok', gap: 'badge warn', missing: 'badge', first: 'badge' }[file.balance];
  return <span className={look}>{f.balance[file.balance]}</span>;
}

/** Every file ever read in. */
export function ImportsSheet({ accounts, show, onClose }: ImportsProps & { onClose: () => void }) {
  const f = useT().files;
  const imports = useImports();
  return (
    <Sheet name={f.last} title={f.allFiles} onClose={onClose}>
      {queryState([imports], !!imports.data) ?? (
        <ul className="group">{imports.data!.map((file) => <ImportItem key={file.id} file={file} accounts={accounts} show={show} />)}</ul>
      )}
    </Sheet>
  );
}

/** What a file brought: counts, the balance, and every line that was left out with its reason. */
export function ImportFacts({ id }: { id: number }) {
  const f = useT().files;
  const format = useFormat();
  const detail = useImport(id);
  const waiting = queryState([detail], !!detail.data);
  if (waiting) return waiting;
  const { done, left_out: leftOut } = detail.data!;
  const counts = (['new', 'known', 'doubt', 'skipped', 'error'] as const).filter((name) => name === 'new' || done[name] > 0);
  const missing = done.missing_cents ?? 0;
  return (
    <>
      <p className="m-0">{counts.map((name) => f.counts[name](done[name])).join(', ')}</p>
      {done.first_day && done.last_day && <p className="sub">{f.period(format.date(done.first_day), format.date(done.last_day))}</p>}
      {!done.undone_at && (
        <div className={`notice ${{ ok: 'ok', gap: 'warn', missing: 'info', first: 'info' }[done.balance]}`}>
          <p className="m-0">{done.balance === 'gap' ? f.balanceGap(format.amount(Math.abs(missing)), missing > 0) : f.balanceText[done.balance]}</p>
        </div>
      )}
      {leftOut.length > 0 && (
        <details className="aside">
          <summary>{f.leftOut}: {format.number(leftOut.length)}</summary>
          <ul className="list">
            {leftOut.map((row) => (
              <li key={row.id} className="row">
                <span className="main">
                  <span className="title">{row.reason ? f.reasons[row.reason] ?? row.reason : f.leftOut}</span>
                  <span className="meta words">{f.line(row.line)}: {row.text}</span>
                </span>
              </li>
            ))}
          </ul>
        </details>
      )}
    </>
  );
}

/** One file, and the way to take it back. */
export function ImportSheet({ id, accounts, onClose }: AccountsProps & { id: number; onClose: () => void }) {
  const f = useT().files;
  const format = useFormat();
  const { confirm, toast } = useFeedback();
  const detail = useImport(id);
  const file = detail.data?.done;
  const undo = useMoneyChange(() => apiFetch<FileImport>(`/v1/imports/${id}/undo`, { method: 'POST' }), () => {
    onClose();
    toast(f.undone);
  });
  const ask = async () => {
    if (file && await confirm(f.confirmUndo(file.by_hand), { confirmLabel: f.undo, danger: true })) undo.mutate();
  };
  return (
    <Sheet name={file ? nameOf(accounts, file.account_id) : f.last} title={file?.file_name ?? ''} text={file && f.readBy(file.by, format.moment(file.created_at))} onClose={onClose}>
      <ImportFacts id={id} />
      {undo.isError && <p className="error" role="alert">{errorText(undo.error)}</p>}
      {file && !file.undone_at && (
        <div className="aside button-row">
          <button type="button" className="button danger" disabled={undo.isPending} onClick={() => void ask()}>{f.undo}</button>
        </div>
      )}
    </Sheet>
  );
}
