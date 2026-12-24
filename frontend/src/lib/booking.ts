/** Whom a booking is about, in the bank's words: its name, else what it was for, else the kind of booking. */
export const payeeOf = (booking: { counterparty: string; purpose: string; booking_type?: string }, none: string) =>
  booking.counterparty || booking.purpose || booking.booking_type || none;
