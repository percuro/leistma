# Reading in files from the bank

leistma gets the bookings from files: open the export in the bank's own website or app, save it, and read it in under *Bookings → Read in a file*. leistma never asks for a bank login and cannot transfer money.

## What can be read

| Bank | File | Balance in it |
|---|---|---|
| DKB, current and savings account | CSV from the account's turnover list | yes |
| DKB, Visa card | CSV | yes |
| N26 | CSV from *Downloads* / *Account statements* | no |
| Trade Republic | CSV of the transactions | no |
| Any bank | CAMT.052 or CAMT.053 (XML; unpack a ZIP first) | usually |
| Any other bank | CSV; which column holds what is asked once per account | no |

A file has at most 5 MB. A CSV is recognised by the names in its header, not by its file name; columns more or less do no harm. The layouts come from public descriptions of these exports, and banks change them: if a file of one of these banks is not recognised, its columns can be assigned like those of any other bank. A report with the header line (without any bookings) helps to add it.

Amounts are whole cents. An account is in euros; a line in another currency is listed as not readable. A payment abroad is no problem, because the bank books it in euros.

## Nothing is left out silently

Each line of a file ends up as one of these, and the file's entry under *Last read in* says how many there are:

| | |
|---|---|
| new | A booking was made |
| already there | The booking exists, from an earlier file or typed in |
| unclear | Looks like a booking that exists, but not quite. The review list asks: keep one, or both |
| skipped | Still pending at the bank, or a line without money |
| not readable | With the line number and the reason |

**Files may overlap.** Two equal bookings on one day are no duplicate: leistma counts them. If the file lists two and the account has one, one is new. A booking counts as the same if the bank gave it the same reference, or if day, amount, name and purpose agree. The same amount within three days, under other words, is *unclear* and is decided by a person.

**A booking you removed stays removed**, also when the next file lists it again. It can be restored.

**Undo** takes back everything a file brought. Bookings that another file lists as well stay.

## Does the balance add up?

If two balances are known, the bookings between them must explain the difference. Otherwise the file's entry says that something is missing, how much, and between which days; the review list names the place too. For banks without a balance in the file, type in today's balance once in a while (*Wealth*, then the account).

## Categories

A booking gets its category from the first of these that knows one:

1. a choice made by hand; nothing ever overrides it
2. a payment between two accounts of the household, recognised by their IBANs: neither income nor expense
3. a rule: "if the name or purpose contains …"; the person's own rules first, then those for everybody
4. what was learned: two bookings of the same payee sorted by hand, and at least four out of five the same way
5. a short list of well-known names, and words such as "salary", "rent" or "loan" in the purpose

What none of them knows is asked once per payee. A proposal is highlighted only when something speaks for it: the same or a similar payee was sorted before, or the payee has the name of somebody in the household.

Everything runs on your own server. No booking leaves it, and there is no language model behind it.

## What others in the household can find out

- An account is private at first. *Balance only* shows others its name and balance, *shared* also its bookings. The server enforces that, not the interface.
- Rules for everybody and the names of your own categories are visible to the whole household. A category called "Divorce lawyer" gives something away even if the bookings are private.
- A shared account learns only from shared accounts, never from private ones.
- A payment to a private account of somebody in the household is recognised as a transfer. Whoever sees the booking learns that the IBAN belongs to the household, not whose it is.
- An IBAN someone else in the household uses for a private account can be entered a second time; leistma does not say so, because the message would give it away.
- A contract marked as joint shows its name and its monthly amount to the household, also if it is paid from a private account; see [Who bears what](planning.md#who-bears-what).
- Whoever has access to the server can read the database and its backups.
