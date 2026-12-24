import { Amount } from '../../components/Amount';
import { useFeedback } from '../../components/feedback-context';
import { Sheet } from '../../components/Sheet';
import { useFormat } from '../../hooks/useFormat';
import { useMoneyChange } from '../../hooks/useMoney';
import { useT } from '../../i18n';
import { apiFetch, errorText } from '../../lib/api';
import type { Contract, MoneyAccount, Suggestion } from '../../lib/types';
import { nameOf } from '../bookings/account-names';

interface SuggestionsProps {
  suggestions: Suggestion[];
  contracts: Contract[];
  accounts: MoneyAccount[];
  onClose: () => void;
}

/** What leistma found by itself: one tap takes everything over, or each for itself. */
export function SuggestionsSheet({ suggestions, contracts, accounts, onClose }: SuggestionsProps) {
  const { fixed: f } = useT();
  const format = useFormat();
  const { toast } = useFeedback();
  const accept = useMoneyChange((ids: number[]) => apiFetch<{ contract_ids: number[] }>('/v1/contracts/suggestions/accept', { method: 'POST', body: JSON.stringify({ booking_ids: ids }) }), (_, ids) => {
    toast(f.accepted(ids.length));
    if (ids.length === suggestions.length) onClose();
  });
  const undo = useMoneyChange((id: number) => apiFetch<void>(`/v1/contracts/${id}`, { method: 'DELETE' }));
  const dismiss = useMoneyChange((id: number) => apiFetch<{ contract_id: number }>('/v1/contracts/suggestions/dismiss', { method: 'POST', body: JSON.stringify({ booking_id: id }) }), ({ contract_id: id }) =>
    toast(f.dismissed, [{ label: f.undo, onClick: () => undo.mutate(id, { onError: (error) => toast(errorText(error)) }) }]));
  const busy = accept.isPending || dismiss.isPending;
  const error = accept.error ?? dismiss.error;
  return (
    <Sheet name={f.suggestions} title={f.suggestionsTitle} text={suggestions.length > 0 ? f.suggestionsText : f.suggestionsNone} onClose={onClose}>
      {error && <p className="error" role="alert">{errorText(error)}</p>}
      {suggestions.length > 1 && (
        <button type="button" className="button primary" disabled={busy} onClick={() => accept.mutate(suggestions.map((found) => found.booking_id))}>{f.acceptAll(suggestions.length)}</button>
      )}
      {suggestions.length > 0 && (
        <ul className="group">
          {suggestions.map((found) => {
            const like = contracts.find((contract) => contract.id === found.resembles);
            return (
              <li key={found.booking_id} className="check-item">
                <div className="top"><p className="title words">{found.name}</p><Amount cents={found.amount_cents} /></div>
                <p className="sub">{f.every[found.every_months]} · {nameOf(accounts, found.account_id)}</p>
                <p className="sub">{like ? f.resembles(like.name) : f.seen(found.payments.length, format.dayMonth(found.payments[0].day))}</p>
                <div className="chips" role="group" aria-label={found.name}>
                  <button type="button" className="chip guess" disabled={busy} onClick={() => accept.mutate([found.booking_id])}>{f.accept}</button>
                  <button type="button" className="chip" disabled={busy} onClick={() => dismiss.mutate(found.booking_id)}>{f.dismiss}</button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </Sheet>
  );
}
