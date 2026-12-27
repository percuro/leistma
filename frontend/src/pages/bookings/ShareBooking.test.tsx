import { describe, expect, it } from 'vitest';
import { META_KEY } from '../../hooks/useMeta';
import { SHARING_KEY } from '../../hooks/useSharing';
import type { Booking, Meta, SharedBooking, SharingGroup } from '../../lib/types';
import { FeedbackProvider } from '../../components/Feedback';
import { BOOKING } from '../../test/money';
import { render, text } from '../../test/render';
import { SharingGroups } from '../account/SharingGroups';
import { ShareForm, SharePart } from './ShareBooking';

const META = { teilma_url: 'https://split.example.org' } as Meta;
const FLAT: SharingGroup = { id: 5, group_name: 'WG', currency: 'EUR', payer_name: 'Alexandra', expires_at: '2027-05-01T10:00:00Z', readable: true };
const SHARED: SharedBooking = {
  mine: true, by: 'Alex', sent_on: '2026-12-20', arrived: true, title: 'Einkauf', group_name: 'WG', url: 'https://split.example.org/g/3/entries/8',
  currency: 'EUR', my_share_cents: 995,
};
const nothing = () => undefined;

const part = (booking: Partial<Booking>, meta: Meta = META) =>
  render(<FeedbackProvider><SharePart booking={{ ...BOOKING, ...booking }} onShare={nothing} onChange={nothing} /></FeedbackProvider>, [[META_KEY, meta]]);
const form = (groups: SharingGroup[], booking: Partial<Booking> = {}) =>
  render(<FeedbackProvider><ShareForm booking={{ ...BOOKING, ...booking }} onDone={nothing} onCancel={nothing} /></FeedbackProvider>, [[META_KEY, META], [SHARING_KEY, { groups }]]);
const profile = (groups: SharingGroup[]) => render(<FeedbackProvider><SharingGroups /></FeedbackProvider>, [[META_KEY, META], [SHARING_KEY, { groups }]]);

describe('SharePart', () => {
  it('offers it for money spent, and only where teilma is connected', () => {
    expect(text(part({}))).toBe('In teilma teilen');
    expect(text(part({ amount_cents: 1990 }))).toBe('');
    expect(text(part({}, { ...META, teilma_url: null }))).toBe('');
  });

  it('says what is there, and leads to it with the provider', () => {
    const shown = part({ shared: SHARED });
    expect(text(shown)).toContain('Am 20.12.2026 als „Einkauf“ in „WG“ geteilt. Dein Anteil war dabei 9,95 €.');
    expect(shown).toContain('href="https://split.example.org/g/3/entries/8?via=provider"');
    expect(text(part({ shared: { ...SHARED, currency: 'JPY', my_share_cents: 995 } }))).toMatch(/dabei 995 (¥|JPY)/);
  });

  it('still says so after teilma was disconnected, without a way to share', () => {
    const shown = text(part({ shared: SHARED }, { ...META, teilma_url: null }));
    expect(shown).toContain('geteilt.');
    expect(shown).not.toContain('Noch einmal teilen');
  });

  it('asks to send once more when no answer came', () => {
    const shown = text(part({ shared: { ...SHARED, arrived: false, url: null, currency: null, my_share_cents: null } }));
    expect(shown).toContain('teilma hat nicht geantwortet.');
    expect(shown).toContain('Noch einmal senden');
    expect(shown).not.toContain('Dein Anteil');
  });

  it('tells others only who shared it and when', () => {
    const theirs = { ...SHARED, mine: false, by: 'Sam', title: null, group_name: null, url: null, currency: null, my_share_cents: null };
    expect(text(part({ shared: theirs }))).toBe('In teilma Sam hat das am 20.12.2026 geteilt.');
  });
});

describe('ShareForm', () => {
  it('starts with the payee and says who will have paid', () => {
    const shown = form([FLAT]);
    expect(shown).toContain('value="Hofladen Ott"');
    expect(text(shown)).toContain('dass Alexandra bezahlt hat');
    expect(text(shown)).not.toContain('zweimal');
    expect(text(form([FLAT], { shared: SHARED }))).toContain('steht sie in teilma zweimal');
  });

  it('cuts long words to what teilma takes', () => {
    expect(form([FLAT], { counterparty: 'x'.repeat(200) })).toContain(`value="${'x'.repeat(120)}"`);
  });

  it('sends people without a usable key to the profile', () => {
    expect(text(form([]))).toContain('Verbinde zuerst eine deiner Gruppen');
    expect(text(form([{ ...FLAT, readable: false }]))).toContain('nicht mehr lesbar');
    expect(form([])).toContain('href="/profile?open=teilma"');
  });
});

describe('SharingGroups', () => {
  it('names each group with who pays there and how long the key is good', () => {
    const shown = text(profile([FLAT, { ...FLAT, id: 6, group_name: 'Urlaub', readable: false }]));
    expect(shown).toContain('WG bezahlt hat dort Alexandra · gültig bis 01.05.2027');
    expect(shown).toContain('Urlaub Der Schlüssel ist nicht mehr lesbar.');
    expect(shown).toContain('Weitere Gruppe verbinden');
  });

  it('starts with the field when there is no group yet', () => {
    expect(text(profile([]))).toContain('Schlüssel aus teilma');
  });
});
