# How leistma works things out

Every amount on *Today* and *Fixed costs* comes from three things: the balances you know, the bookings of the last two years, and the contracts you confirmed. Nothing is guessed about people, and nothing that is estimated is shown as if it were known: an estimate says "about", and its line in the curve is dotted.

## Regular payments

leistma looks for payments to the same payee that come every month, every two, three or six months, or once a year.

- **When it asks:** after three payments (two if they come only every six or twelve months). If the amount is another one each time, it takes four, unless the category already says that it is a contract, such as electricity or rent.
- **Shopping is not a contract:** for groceries, restaurants, fuel and the like it asks only if the amount is exactly the same each time.
- **A contract counts once you say so.** "Not a contract" is remembered; the message offers to undo it.
- **Which payment belongs to it** is worked out anew each time from payee, day and amount, and stored nowhere. Undoing a file or reading one in again breaks nothing.
- **Weekends and bank holidays:** a salary is expected on the bank day before, everything else on the one after.
- **A payment that does not come** is still expected for seven days. After two that stayed away (one, for yearly ones) the contract rests; the next payment wakes it up.
- **The amount follows the payments.** A new price after a time with the same one is mentioned for sixty days.

## Payments planned once

A back payment, a holiday, a refund: *Fixed costs → Add* with "only once" and the day. It is subtracted from what is free as soon as it is due before payday, and it counts neither in the month's fixed costs nor in what the household shares. The booking that belongs to it is found by its payee, from fourteen days before the day until thirty-one after it, or by the exact amount within fourteen days. Then the plan is over; without a booking it is over a week after its day, until a late one arrives.

## Notice periods

With the end of the term, the notice period and what happens afterwards, leistma works out the last day on which you can cancel. *Today* names it sixty days ahead, notifications come thirty and seven days before it. Enter a contract as cancelled and leistma says if it is still charged.

leistma knows what you typed in, not the contract itself. Consumer contracts in Germany made since March 2022 may usually be cancelled at any time with one month's notice after the first term; "can be cancelled at any time" is the choice for them.

## Free until payday

| | |
|---|---|
| On the current accounts | the known balance, card debts subtracted |
| Since then, estimated | contracts that were due after that day, and usual spending if the balance is older than three days |
| Still to be charged | every contract due before payday |
| Still to come | other income before payday |
| Set aside for yearly costs | the part of a yearly premium that has to be there by now, if it is kept on the account |
| Buffer | what you never want to touch |

Payday is the next expected payment of a contract marked as such, within 62 days. Without one, leistma counts to the end of the month. Groceries are **not** subtracted: what is free is what you live on until then. The card says so, with the day of the balance it is worked out from; a balance older than fourteen days gets a line of its own with the way to a new one.

*Usual spending* is what went out without a contract: the middle one of the last three stretches of thirty days, so a single large purchase does not change it. The curve uses it for the coming five weeks.

A transfer between two of the accounts that count here changes nothing and is left out.

## Savings for bad days

What is in the chosen accounts, less what lies there for yearly costs, divided by what a month costs: all contracts plus usual spending. Savings and investments are not costs. The goal is three months until you choose another one.

## Who bears what

Joint costs are the contracts of shared accounts, those somebody marked as joint, and an amount for groceries if you want one. They are divided by income, equally, or by fixed amounts, always in whole cents that add up again.

- **Everybody sees** the name and the monthly amount of every joint contract, also of one that is paid from a private account. The form says so at the box.
- **An income** is returned to nobody but the person it belongs to. But who knows their own income and the shares can work out the other one. The form says that too, before anything is typed in.
- Anybody in the household can change how the costs are divided; everybody types in their own income.
