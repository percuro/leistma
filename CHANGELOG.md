# Changelog

## 1.0.0 (2026-12-29)

The first stable release. Tried as 1.0.0-rc.1 in the author's household; since then only the version and the docs have changed.

- **One invitation for all apps:** an admin of the instance who connects vorzimma can let it give others an account here. Whoever gets an invitation in vorzimma then comes to a single page here: it says what vorzimma may do, makes the account and connects, in one go. Before, that was a link of its own, an account and connecting, one after the other. See [docs/api.md](docs/api.md#inviting-somebody-from-there).
- **An invitation with an account that is there:** opened with the login provider, a link for a new account no longer says that this login already belongs to an account; it logs in with that account, and the link can still be used by somebody else.
- After logging in with the provider, the page that was asked for opens, not always the start page.
- **Three steps to the first number:** *Today* starts with an account, its balance and the fixed costs, one after the other, and says what the others in the household can see.
- **Today is calmer:** what has nothing to say is a line or missing. The card says that shopping is not subtracted yet and of which day the balance is; after two weeks it asks for a new one, and the reminder for old files now also comes for a balance that was typed in.
- **Payments planned once:** a back payment, a holiday or a refund counts in what is free until payday and is over once it is booked.
- **A contract in two stages:** name, amount, how often and when; the rest is below *More*.
- Four places instead of five: *Old age* is now below *Wealth*, under the same address. Files that were taken back are only in the list of all files.
- **The same words in all apps of the household,** and one way to share a link, as a QR code too.
- A long press on the app's icon adds a booking or reads in a bank statement (Android and desktop).
- **What stays until 2.0** is written down in [docs/api.md](docs/api.md#stability): what a key can read, how a start page connects, the settings, the data.
- No migration.

## 0.1.0-rc.3 (2026-12-28)

- **Connected with a tap:** with `VORZIMMA_URL` set, vorzimma, the household's overview, no longer needs a key copied over. It opens leistma, leistma says in words what vorzimma may read, and after *Connect* it goes back. The connection is listed in the profile under the keys for other apps and can be ended there or in vorzimma. It reads what a key could read before, nothing more; see [docs/api.md](docs/api.md#connecting-vorzimma).
- Fixed: in Safari, a tap on a link that leads out of the app could be undone by the app loading itself again.
- Fixed: a key that was withdrawn but is still in use elsewhere could lock out the valid keys that come from the same address, for a quarter of an hour at a time.
- **The first version to install without building it:** the image is `ghcr.io/percuro/leistma`, for amd64 and arm64, signed; see [Installation](docs/self-hosting.md).
- Updated packages, among them FastAPI 0.168, SQLAlchemy 2.1.10, cryptography 51, Python 3.13.18 in the image, React Query and Vite 8.4. What every page needs is now a file of its own, so an update of the app loads less anew.
- No migration.

## 0.1.0-rc.2 (not released)

- **Sharing a booking in teilma**, the household's app for shared expenses: *Share in teilma* at a booking sends the amount, the day and words that can be changed first, nothing else. Everyone enters a key of their own for each group (profile → *Sharing with teilma*); it can add expenses there and is stored encrypted. The booking then says when and where it was shared, and leads there. If an answer gets lost, the same can be sent once more and is still entered only once. Off unless `TEILMA_URL` and `SECRETS_KEY` are set; see [Sharing a booking in teilma](docs/sharing.md).
- The database gets two new tables; nothing in the existing ones changes. Going back to rc.1 needs the backup from before the update.

## 0.1.0-rc.1 (not released)

- **Accounts:** current and savings accounts, cards, cash, depots, loans and things of value; each one private, balance only, or shared with the household.
- **Files from the bank:** CAMT and the CSV of DKB, N26 and Trade Republic, any other CSV after assigning its columns once. Files may overlap, every line is accounted for, a file can be undone, and leistma says when the balance does not add up.
- **Bookings:** search, categories, rules, and a review list that asks once per payee.
- **Free until payday:** what is on the accounts, less everything that is still charged before the salary, with the balance of the coming five weeks as a curve.
- **Fixed costs:** regular payments are found in the bookings and taken over with a tap; yearly premiums are set aside month by month, new prices and the last day to cancel are named.
- **Who bears what:** joint costs by income, equally or by fixed amounts, without anybody's income being shown to the others.
- **Savings for bad days** in months of what life costs, and what each month went for beside what is usual.
- **Wealth** over time, from the balances that are known.
- **Old age:** what comes in each month at 63, 65, 67 and 70 after tax and health insurance, in today's money, once carefully and once favourably, beside what a month will need. From the yearly letter of the German statutory pension insurance, company and private contracts and the accounts meant for it. Working less, parental leave and buying a home can be tried out and counted in. Every assumption can be changed, every rule names its law, and nobody else sees it until it is shared.
- **For the household's overview:** with a key of their own, another app can read what is free until payday and which contracts are due before then (`GET /api/v1/overview/today`), as vorzimma does. It reads only what the person themselves sees.
- **Reminders** by Web Push, at the hour each person chooses: the last day to cancel a contract, accounts running short before the salary, and no new file for two weeks. A message never contains amounts.
