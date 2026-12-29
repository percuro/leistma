# How leistma works out old age

The page *Old age*, below *Wealth*, answers one question: how much can you spend each month from the day you stop working until you are 95, after tax and insurance, in today's money? German law applies. The answer is a range, not a promise: once with a low return and small pension increases, once with higher ones.

It is an estimate for one person, made from what that person typed in. It is not tax or pension advice.

## What you type in

| | Where it comes from |
|---|---|
| Birthday, children, church tax, health insurance | you |
| Points and the day up to which they count | the yearly letter of the pension insurance (*Renteninformation*), once a year |
| Yearly income before tax, as it is today | you, together with the letter |
| Since when you are insured | you; without it 35 insured years count as reached, 45 do not |
| Pensions from contracts | the yearly letter of the provider: a monthly amount, or capital and what you pay in |
| Savings for old age | the accounts of yours that you choose, at their latest known value |
| What you need a month | you; the hint is what a month costs now |

Without a birthday and a letter there is no result, and the page says what is missing. Nothing missing is counted as 0.

## The law, one file a year

`backend/app/services/pension/rules_2026.toml` holds every number with the section it comes from, `rules_2027.toml` only what changes. The newest file that is not from after the current year counts; the page names it ("rules of 2027"). A new year needs a new file: point value (July), average earnings and ceilings (autumn), tax tariff, contribution rates.

## The calculation

**Units.** Everything is in today's money. *p* is the rise of prices, *r* the return after costs, *a* the yearly increase of pensions (2 %, 2 to 5 %, 1 to 2 % until you change them). The low answer uses the low *r* with the low *a*, the high one both high ones. In today's money savings grow by (1 + r) / (1 + p) a year and pensions by (1 + a) / (1 + p). Amounts in the law that move with wages or prices (tax tariff, flat amounts, ceilings, least contribution) stay the same in today's money. Amounts that stay the same in euros (allowances, the tax-free part of a pension, contracts without an increase) lose value.

**Until work ends.**

1. An age is reached with the end of the day before the birthday. Work ends, and a pension starts, with the first month at whose beginning the age is reached: born on 1 May, May itself; born on 12 May, June. The months from the current one (included) to that one (not included) are counted.
2. Points: those of the letter, plus for every month after its day (from the following month on) income / average earnings / 12, with the income up to the ceiling.
3. Savings: every month they grow by the twelfth root of the yearly growth, then what you save is added (always the same in today's money). What was paid in is kept as well, because only gains are taxed: today's value counts as paid in, and what is paid in loses value with prices, since tax falls on gains in euros.
4. Contracts with capital grow in the same way, with a twelfth of the yearly allowance each month. The allowance is worked out for each calendar year in the euros of that year (payment and income raised by prices since this year) and then turned into today's money. It is calculated on the payments of all subsidised contracts together and divided among them by what goes into each. One contract from 2027 on brings the new rules for all of them. A child counts from the year of birth to the year in which it turns 18.

**When the statutory pension starts.** As soon as the law allows after work ends: at the regular age or later with 0.5 % more for each month; with 45 insured years at the lower age without a deduction, which goes before the next rule even if that one would start sooner; with 35 years from 63 with 0.3 % less for each month before the regular age; else at the regular age. Insured years are counted from the middle of the year you give to the end of work.

**Afterwards, in years.** Year *k* = 0, 1, … starts *k* years after the end of work; the last one ends at the last age. All values are those of the middle of the year (*k* + ½ years after the end of work).

1. Statutory pension: points × factor × value of a point × increases since today, for the months of the year in which it is paid.
2. Contracts with a known amount: the letter names euros of the day the payment starts, so the amount is divided by the rise of prices until then, and changes from then on by (1 + own increase) / (1 + p) a year. A civil servant's pension and "other" are typed in in today's money and keep their value. If work goes on longer, the payment starts with the end of work and the same number of euros.
3. Contracts with capital: from the chosen age (or the end of work, if later) to the last age the same amount in today's money each year, while the rest goes on earning. The value is that of the first day; the payments count at the middle of each year.
4. Insurance, each month: see below.
5. Tax, each year: see below. What is taxed of the statutory and of a basis pension depends on the year it starts. For the statutory pension the tax-free part is worked out for the first year of payment and stays the same in euros from then on; for a basis pension the share is used every year.
6. The savings pay what is missing, sold in the middle of the year; what is left over in a year is added to them. The share of gains in what is sold is the share in the whole. Tax and contributions on the gains come out of what is sold as well. The result is the highest amount, the same every year, at which the savings never fall below 0. It is never less than 0: before the statutory pension the least contribution to the insurance can be more than a small contract pays, and then the page shows 0 and the need as missing.

**What comes from where.** Each year the tax is divided by what each income adds to the taxable one. The averages over all years make the parts of the column; one's own savings are what is missing to the result.

### Insurance

- **Insurance for pensioners** (*KVdR*): on the statutory pension half of the general rate with the average extra rate, and the whole care rate. On company pensions both in full, but nothing up to a twentieth of the reference amount, and for health insurance that much is always free (not for civil servants' pensions). Private and subsidised contracts and gains cost nothing. All together up to the ceiling, the statutory pension first.
- **Voluntary members:** the same without the amounts that are free, so company pensions count from the first euro, and in addition full contributions on private, basis and subsidised contracts and on the taxable part of gains, at the reduced rate, at least on a third of the reference amount. The pension insurance pays its half on the statutory pension.
- **Between the end of work and the statutory pension** everybody in the public insurance is a voluntary member.
- **Private insurance:** your premium, which is taken to rise with prices, less the half the pension insurance pays, at most half of the premium.
- Without children the higher care rate counts.

### Tax

- Fully taxed: company pensions, subsidised contracts, civil servants' pensions. By the year of the start: statutory and basis pensions. By the age at the start: private pensions. "Other" is typed in as it is paid out and neither taxed nor insured.
- Less 102 euros for expenses, 36 euros flat, and the contributions to health and care insurance (of a private premium 80 % of what is left after the half of the pension insurance).
- Gains: 30 % free as for equity funds, 1,000 euros a year free, then 25 % with solidarity surcharge and church tax, or the tariff if that is less.
- Everybody is taxed alone.

## What if

Part time, parental leave, buying a home: each can be switched on and shows what it changes, with everything else as it is switched on at the moment. Each starts in January of its year; a home of the current year counts from this month, one of an earlier year is in the balances already.

- **Part time:** points only for that part of the income, for so many months, and the change of what is saved.
- **Parental leave:** no points from work for so many months, but 0.0833 a month for three years after the start if they count for this person, together up to the ceiling. Older children are in the letter already.
- **Buying a home:** the equity is taken from the savings together with the flat tax on the gains in what has to be sold for both, what is saved changes until work ends, and the need in old age becomes smaller.

## Compared with the letter

If you type in the pension the letter promises at the regular age without increases, the page shows it beside leistma's own: points at that age × value of a point. A few percent are normal, because the letter goes on with the average of the last five years. More than that means that a number is wrong.

## Checked twice

The rules, and four invented people from beginning to end, were worked out a second time from the law and this page alone, without knowing the code. Where the two differed, the cause was found and the wrong side corrected. The four people are kept in `backend/tests/fixtures/pension-recheck.json`; every test run compares them.

## Left out on purpose

Each of these makes the answer a little too low rather than too high, unless it says otherwise:

- the allowance of an old Riester contract depends on the income of the year before; here it is the income of today
- the tax-free part of a statutory pension is fixed by the first full year; here by the first year of payment, taken as a full one
- a second flat amount of 102 euros for civil servants' pensions beside another pension (§ 9a EStG)
- joint taxation of couples, widow's and widower's pensions
- the allowance for people over 64 (§ 24a EStG) and the one for civil servants' and some company pensions (§ 19 EStG), which both shrink every year
- the tax saved now by paying into subsidised contracts (§ 10a EStG), the 200 euros for savers under 25, the allowance through a spouse
- free insurance through a spouse, the discount in the care insurance for several children under 25
- the supplement for low pensions (*Grundrente*), points for training, care, unemployment and years with small children beyond the three
- church tax as a deduction, the yearly advance tax on funds
- *too high rather than too low:* a company pension stays as typed in even if you stop earlier than the letter assumes; the drop of the pension level after 2031 is only in the range of the increases; gains of today's savings are not taxed, only new ones
