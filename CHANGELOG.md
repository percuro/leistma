# Changelog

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
