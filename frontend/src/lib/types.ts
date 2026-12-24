export interface Me {
  id: number;
  username: string;
  display_name: string;
  locale: 'de' | 'en' | null;
  role: 'admin' | 'user';
  /** Confirmed address, and one waiting for confirmation */
  email: string | null;
  email_pending: string | null;

  today: string;
  timezone: string;
  /** false: logs in through the OIDC provider only */
  has_password: boolean;
  oidc?: OidcLink | null;
}

/** The account's link to the OIDC provider, as the provider last described it */
export interface OidcLink {
  email: string | null;
  preferred_username: string | null;
  linked_at: string;
}

export interface Meta {
  version: string;
  registration: 'invite' | 'open';
  setup_needed: boolean;
  links: { imprint_url: string | null; privacy_url: string | null; terms_url: string | null };
  /** E-mail is set up: forgotten password, addresses, links by mail */
  mail: boolean;
  /** Web Push: the key for subscribing; null = push notifications are off on this instance */
  vapid_public_key: string | null;
  /** Passwords can be used */
  password_login: boolean;
  /** Login through an OIDC provider; null = not set up. label: name on the button */
  oidc: { label: string | null } | null;
  /** The household's overview (VORZIMMA_URL); opened from there, the top bar links back */
  vorzimma_url?: string | null;
}

export interface NotifySettings {
  /** On the clock of the instance's time zone */
  hour: number;
  cancel: boolean;
  low: boolean;
  file: boolean;
}

export interface NotificationsState {
  settings: NotifySettings;
  /** This login receives push notifications */
  this_device: boolean;
  devices: number;
}

export interface DeviceSession {
  id: number;
  created_at: string;
  last_seen_at: string | null;
  device: string | null;
  current: boolean;
  /** How the session was started */
  auth_method: 'password' | 'oidc';
}

export interface ApiKey {
  id: number;
  label: string;
  scopes: string[];
  created_at: string;
  last_used_at: string | null;
  expires_at: string | null;
  revoked_at: string | null;
}

export interface ApiKeyCreated extends ApiKey {
  /** Shown once */
  token: string;
}

export interface AdminUser {
  id: number;
  username: string;
  display_name: string;
  email: string | null;
  role: 'admin' | 'user';
  is_active: boolean;
  created_at: string;
  last_seen_at: string | null;
  /** false = logs in through the OIDC provider only */
  has_password: boolean;
  oidc_linked: boolean;
}

export interface InvitationCreated {
  id: number;
  purpose: 'signup' | 'password_reset';
  url: string;
  expires_at: string;
  email_sent: boolean;
}

export interface InvitationRead {
  id: number;
  purpose: 'signup' | 'password_reset';
  role: 'admin' | 'user' | null;
  note: string | null;
  email: string | null;
  target_username: string | null;
  created_by_username: string | null;
  created_at: string;
  expires_at: string;
}

/** Open registration with e-mail: the account follows once the link in the mail is used */
export interface RegistrationPending {
  email: string;
}

export type InvitationKind = 'signup' | 'password_reset' | 'verify_email' | 'registration';

export interface InvitationInfo {
  kind: InvitationKind;
  username: string | null;
  /** verify_email, registration: the address being confirmed */
  email: string | null;
  expires_at: string;
}

export type SecurityDetails = Record<string, string | number | boolean | null>;

export interface SecurityEvent {
  id: number;
  created_at: string;
  event: string;
  actor_user_id: number | null;
  actor_username: string | null;
  target_user_id: number | null;
  target_username: string | null;
  /** Only for failed attempts and blocks, shortened: IPv4 /24, IPv6 /48 */
  ip_prefix: string | null;
  details: SecurityDetails;
}

export interface SecurityEventPage {
  events: SecurityEvent[];
  next_before_id: number | null;
  /** SECURITY_LOG_DAYS: how long entries are kept */
  retention_days: number;
}

/** An entry about the own account; an instance admin who acted stays unnamed */
export interface OwnSecurityEvent {
  id: number;
  created_at: string;
  event: string;
  actor: 'self' | 'admin' | null;
  ip_prefix: string | null;
  details: SecurityDetails;
}

export interface OwnSecurityEventPage {
  events: OwnSecurityEvent[];
  next_before_id: number | null;
}

// ---------- Money: amounts are whole cents ----------

export type AccountKind = 'giro' | 'savings' | 'credit_card' | 'cash' | 'depot' | 'loan' | 'asset';
export type Bank = 'dkb' | 'n26' | 'trade_republic' | 'other';
export type Visibility = 'private' | 'balance' | 'shared';

export interface Member {
  id: number;
  name: string;
}

export interface MoneyAccount {
  id: number;
  name: string;
  kind: AccountKind;
  bank: Bank;
  owner_id: number;
  mine: boolean;
  visibility: Visibility;
  /** False: only the balance is shared */
  reads_bookings: boolean;
  has_bookings: boolean;
  archived: boolean;
  /** Null: no balance is known yet */
  standing: { amount_cents: number; known_on: string } | null;
  iban_hint: string | null;
  last_booking_on: string | null;
  gaps: number;
}

export interface MoneyAccounts {
  accounts: MoneyAccount[];
  members: Member[];
}

export interface Balance {
  id: number;
  day: string;
  amount_cents: number;
  source: 'file' | 'manual';
}

/** Between two known balances the bookings do not explain the difference */
export interface Gap {
  account_id: number;
  after: string;
  until: string;
  /** Positive: money came in that no booking tells of */
  missing_cents: number;
}

export interface Holding {
  isin: string;
  name: string;
  shares: string;
  paid_cents: number;
}

export interface CsvMapping {
  booked_on: string;
  amount: string;
  counterparty: string | null;
  purpose: string | null;
  counterparty_iban: string | null;
  decimal: ',' | '.';
}

export interface MoneyAccountDetail {
  account: MoneyAccount;
  balances: Balance[];
  gaps: Gap[];
  holdings: Holding[];
  csv_mapping: CsvMapping | null;
}

export interface CsvColumns {
  columns: string[];
  samples: string[][];
  guess: Partial<Record<keyof CsvMapping, string | null>>;
}

export interface FileImport {
  id: number;
  account_id: number;
  file_name: string;
  format: string;
  by: string;
  created_at: string;
  undone_at: string | null;
  first_day: string | null;
  last_day: string | null;
  new: number;
  known: number;
  doubt: number;
  skipped: number;
  error: number;
  /** Sorted or annotated by hand since: lost when it is undone */
  by_hand: number;
  balance: 'missing' | 'first' | 'ok' | 'gap';
  missing_cents: number | null;
}

/** Either the file was read in, or its columns have to be explained first */
export interface ImportAnswer {
  done: FileImport | null;
  columns: CsvColumns | null;
}

export interface ImportRow {
  id: number;
  line: number;
  status: 'new' | 'known' | 'doubt' | 'skipped' | 'error';
  reason: string | null;
  text: string;
}

export interface ImportDetail {
  done: FileImport;
  left_out: ImportRow[];
}

export interface Booking {
  id: number;
  account_id: number;
  booked_on: string;
  value_on: string | null;
  amount_cents: number;
  counterparty: string;
  counterparty_iban: string | null;
  purpose: string;
  booking_type: string;
  category: string | null;
  category_source: 'manual' | 'rule' | 'learned' | 'list' | 'transfer' | null;
  note: string;
  by_hand: boolean;
  trade: { isin: string; name: string; shares: string } | null;
}

export interface BookingPage {
  bookings: Booking[];
  count: number;
  sum_cents: number;
  next: string | null;
}

export interface Doubt {
  row_id: number;
  account_id: number;
  file_name: string;
  booked_on: string;
  amount_cents: number;
  counterparty: string;
  purpose: string;
  resembles: Booking;
}

/** Bookings of one payee without a category: one answer is enough for all */
export interface Unsorted {
  payee: string;
  booking_ids: number[];
  count: number;
  sum_cents: number;
  latest: Booking;
  suggestions: string[];
  /** The first of them, when it comes from the same or a similar payee */
  guess: string | null;
}

export interface Review {
  doubts: Doubt[];
  unsorted: Unsorted[];
  gaps: Gap[];
  more: number;
  total: number;
}

export type CategoryKind = 'expense' | 'income' | 'saving' | 'transfer';

export interface Category {
  key: string;
  kind: CategoryKind;
  /** Null: built in, the interface has its name */
  name: string | null;
  archived: boolean;
  count: number;
}

export interface SortingRule {
  id: number;
  words: string;
  category: string;
  shared: boolean;
}

export interface Wealth {
  total_cents: number;
  months: { day: string; total_cents: number }[];
  /** Accounts the months know only from this day on: the jump is no gain */
  joined: { account_id: number; day: string }[];
  unknown: number[];
}

export interface Overview {
  date: string;
  to_review: number;
}
