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
  /** The app for shared expenses (TEILMA_URL); null = bookings cannot be shared there */
  teilma_url?: string | null;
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
  /** It is in teilma as well */
  shared: SharedBooking | null;
}

/** What is known about a booking in teilma; to others who read the account only who shared it and when. */
export interface SharedBooking {
  mine: boolean;
  by: string;
  sent_on: string;
  /** False: no answer came, it may or may not be there */
  arrived: boolean;
  title: string | null;
  group_name: string | null;
  url: string | null;
  /** Of the group; `my_share_cents` is in it */
  currency: string | null;
  my_share_cents: number | null;
}

/** A group in teilma the person has given a key for */
export interface SharingGroup {
  id: number;
  group_name: string;
  currency: string;
  /** Who has then paid there */
  payer_name: string;
  expires_at: string | null;
  /** False: the key has to be entered again */
  readable: boolean;
}

export interface Sharing {
  groups: SharingGroup[];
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

/** What another app may show of today. It also says what is free and what is due; here that comes with the outlook. */
export interface Overview {
  date: string;
  to_review: number;
}

// ---------- Contracts and looking ahead ----------

/** In months; 0: once, on the day it is planned for */
export type Every = 0 | 1 | 2 | 3 | 6 | 12;
export type Reserve = 'account' | 'elsewhere' | 'none';
export type NoticeUnit = 'weeks' | 'months';

export interface Payment {
  booking_id: number;
  day: string;
  amount_cents: number;
}

export interface Contract {
  id: number;
  account_id: number;
  name: string;
  /** What the next payment will probably be; negative: goes off the account */
  amount_cents: number;
  monthly_cents: number;
  every_months: Every;
  /** The day agreed for the next payment, and the day it will be booked; null: nothing is expected any more */
  due_on: string;
  next_on: string | null;
  category: string | null;
  /** By a person; else it follows the last payment */
  category_chosen: boolean;
  kind: CategoryKind;
  is_payday: boolean;
  is_joint: boolean;
  reserve: Reserve;
  set_aside_cents: number;
  term_ends_on: string | null;
  notice_count: number | null;
  notice_unit: NoticeUnit;
  renews_months: number;
  /** The last day to cancel; `otherwise`: how long it runs without a word, null: from ends_on it can be cancelled any time */
  notice: { by: string; ends_on: string; otherwise: string | null; soon: boolean } | null;
  /** Cancelled to this day */
  ends_on: string | null;
  note: string;
  /** rests: the last payments did not come; ended: cancelled, and the day has passed */
  state: 'runs' | 'rests' | 'ended';
  new_price: { on: string; before_cents: number; after_cents: number } | null;
  paid_after_end: Payment | null;
  /** The newest first */
  payments: Payment[];
}

/** What a form about a contract sends; null for the category, the payday and the household: leistma decides */
export interface ContractValues {
  account_id: number;
  name: string;
  amount_cents: number;
  every_months: Every;
  due_on: string;
  category: string | null;
  is_payday: boolean | null;
  is_joint: boolean | null;
  reserve: Reserve;
  term_ends_on: string | null;
  notice_count: number | null;
  notice_unit: NoticeUnit;
  renews_months: number;
  ends_on: string | null;
  note: string;
}

/** Regular payments nobody has called a contract yet */
export interface Suggestion {
  booking_id: number;
  account_id: number;
  name: string;
  amount_cents: number;
  every_months: Every;
  next_on: string;
  category: string | null;
  payments: Payment[];
  /** The contract that would get these payments, instead of a new one */
  resembles: number | null;
}

export interface Contracts {
  contracts: Contract[];
  suggestions: Suggestion[];
  monthly_costs_cents: number;
  monthly_income_cents: number;
  monthly_saving_cents: number;
}

export interface CurvePoint {
  day: string;
  amount_cents: number;
  /** False: expected */
  known: boolean;
}

export interface Coming {
  contract_id: number;
  account_id: number;
  name: string;
  day: string;
  amount_cents: number;
  category: string | null;
}

export interface Notice {
  kind: 'cancel' | 'paid_after_end';
  contract_id: number;
  name: string;
  day: string;
  ends_on: string;
  otherwise: string | null;
}

export interface OutlookSettings {
  everyday_accounts: number[];
  emergency_accounts: number[];
  buffer_cents: number;
  emergency_months: number;
}

export interface Outlook {
  today: string;
  /** The next income, or the first day of the next month if none is expected */
  until: string;
  until_payday: boolean;
  days: number;
  accounts: { account_id: number; amount_cents: number | null; known_on: string | null }[];
  known_on: string | null;
  /** The signed lines add up to free_cents; null: no balance is known */
  free: {
    free_cents: number;
    per_day_cents: number;
    on_accounts_cents: number;
    since_contracts_cents: number;
    since_spending_cents: number;
    due_cents: number;
    income_cents: number;
    reserve_cents: number;
    buffer_cents: number;
  } | null;
  /** Usually spent in a day besides contracts */
  daily_cents: number | null;
  curve: CurvePoint[];
  low: CurvePoint | null;
  coming: Coming[];
  emergency: {
    accounts: number[];
    unknown: number[];
    amount_cents: number | null;
    reserved_cents: number;
    /** Costs of a month; null: nothing to go by */
    need_cents: number | null;
    target_months: number;
  };
  notices: Notice[];
  contracts: number;
  suggestions: number;
  settings: OutlookSettings;
}

export type SplitMethod = 'income' | 'equal' | 'fixed';

export interface Share {
  user_id: number;
  name: string;
  takes_part: boolean;
  /** What the method needs of this person is there */
  complete: boolean;
  share_cents: number | null;
  percent: number | null;
  /** Joint costs that go off this person's own account */
  pays_cents: number;
  /** Still to be put into the shared purse; negative: gets something back */
  rest_cents: number | null;
}

export interface Split {
  method: SplitMethod;
  costs: { contract_id: number; name: string; monthly_cents: number; paid_by: number | null }[];
  costs_cents: number;
  extra_cents: number;
  shares: Share[];
  /** With fixed amounts: what they lack (negative) or leave over */
  left_cents: number | null;
  my_income_cents: number | null;
  my_fixed_cents: number | null;
  income_hint_cents: number | null;
}

export interface MonthGlance {
  month: string;
  /** Months whose bookings are here, the newest first */
  months: string[];
  /** The day until which the running month is known */
  known_on: string | null;
  spent: { category: string | null; amount_cents: number; usual_cents: number | null }[];
  spent_cents: number;
  usual_cents: number | null;
  income_cents: number;
  saved_cents: number;
}

export type Insurance = 'pensioner' | 'voluntary' | 'private';
export type ProvisionKind = 'company' | 'civil_service' | 'riester' | 'savings_plan' | 'basis' | 'private' | 'other';
export type ScenarioKind = 'part_time' | 'parental_leave' | 'house';

export interface PensionProfile {
  born_on: string | null;
  need_cents: number | null;
  /** What a month costs now, as far as it is known */
  need_hint_cents: number | null;
  wish_age: number | null;
  insured_since: number | null;
  insurance: Insurance;
  premium_cents: number | null;
  /** Their years of birth */
  children: number[];
  gets_child_allowance: boolean;
  church_tax: 0 | 8 | 9;
  /** Accounts that count, and those of them without a known balance */
  accounts: number[];
  unknown: number[];
  savings_cents: number;
  saving_cents: number;
  is_shared: boolean;
}

export interface PensionStatement {
  id: number;
  stated_on: string;
  /** Ten-thousandths of a point */
  points: number;
  income_cents: number;
  promised_cents: number | null;
}

export interface ProvisionValues {
  name: string;
  kind: ProvisionKind;
  from_age: number;
  /** Null: worked out from what is in the contract and what goes in */
  amount_cents: number | null;
  increase_bp: number;
  capital_cents: number;
  monthly_cents: number;
  stated_year: number | null;
}

export interface Provision extends ProvisionValues {
  id: number;
}

export interface ScenarioValues {
  kind: ScenarioKind;
  from_year: number;
  months: number;
  income_percent: number;
  is_credited: boolean;
  saving_change_cents: number;
  equity_cents: number;
  relief_cents: number;
  is_active: boolean;
}

export interface Scenario extends ScenarioValues {
  id: number;
  is_over: boolean;
  /** What it changes a month, switched on or not */
  effects: { age: number; low_cents: number; high_cents: number }[];
}

/** What there is a month if work ends at this age */
export interface PensionAge {
  age: number;
  year: number;
  low_cents: number;
  high_cents: number;
  /** They add up to the lower amount */
  parts: { statutory_cents: number; company_cents: number; subsidised_cents: number; own_cents: number };
  need_cents: number | null;
  verdict: 'enough' | 'tight' | 'short' | null;
  pension_age_months: number;
  /** Thousandths: -144 is 14.4 % less */
  pension_change: number;
  pension_gross_cents: number | null;
  savings_cents: number | null;
}

/** Hundredths of a percent a year */
export interface PensionRates {
  prices_bp: number;
  return_low_bp: number;
  return_high_bp: number;
  adjustment_low_bp: number;
  adjustment_high_bp: number;
}

export interface PensionAssumptions extends PensionRates {
  last_age: number;
  /** Something is not the default */
  changed: boolean;
}

/** Only for the person it belongs to */
export interface PensionMine {
  profile: PensionProfile;
  /** The latest one first */
  statements: PensionStatement[];
  provisions: Provision[];
  /** What the letter promises at the regular age, beside the same thing worked out here */
  compared: { promised_cents: number; worked_out_cents: number; age_months: number } | null;
}

export interface Pension {
  person_id: number;
  people: { id: number; name: string; is_shared: boolean }[];
  is_shown: boolean;
  missing: ('birthday' | 'statement' | 'years')[];
  need_cents: number | null;
  wish_age: number | null;
  stated_on: string | null;
  ages: PensionAge[];
  scenarios: Scenario[];
  assumptions: PensionAssumptions | null;
  rules: { year: number; is_current: boolean; sources: { cite: string; url: string }[] };
  mine: PensionMine | null;
}
