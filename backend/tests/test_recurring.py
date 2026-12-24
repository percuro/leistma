from datetime import date, timedelta
from unittest import TestCase
from unittest.mock import patch

from app.services import recurring
from app.services.bank_days import add_months, bank_day, months_between
from app.services.recurring import Payment, Plan, find, follow

TODAY = date(2026, 11, 24)


def payments(*rows: tuple[date, int]) -> list[Payment]:
    return [Payment(number, day, cents) for number, (day, cents) in enumerate(sorted(rows), start=1)]


def monthly(day: int, cents, months: int = 6, last: date = date(2026, 11, 1), before: bool = False):
    """The amounts from the latest month back; one amount for all of them if it is a number."""
    amounts = [cents] * months if isinstance(cents, int) else cents
    return payments(
        *((bank_day(add_months(last, -step, day), before=before), amount) for step, amount in enumerate(amounts))
    )


class BankDaysTests(TestCase):
    def test_holidays_and_weekends_move_the_day(self):
        # Good Friday and Easter Monday 2027
        self.assertEqual(bank_day(date(2027, 3, 26), before=False), date(2027, 3, 30))
        self.assertEqual(bank_day(date(2027, 3, 29), before=True), date(2027, 3, 25))
        self.assertEqual(bank_day(date(2026, 12, 25), before=False), date(2026, 12, 28))
        self.assertEqual(bank_day(date(2026, 11, 24), before=True), date(2026, 11, 24))
        for year, easter_monday in ((2024, date(2024, 4, 1)), (2025, date(2025, 4, 21)), (2038, date(2038, 4, 26))):
            self.assertGreater(bank_day(easter_monday, before=False), easter_monday, year)

    def test_months(self):
        self.assertEqual(add_months(date(2027, 1, 31), 1), date(2027, 2, 28))
        self.assertEqual(add_months(date(2027, 2, 28), -2, 31), date(2026, 12, 31))
        self.assertEqual(months_between(date(2026, 1, 15), date(2026, 3, 14)), 1)
        self.assertEqual(months_between(date(2026, 1, 15), date(2027, 1, 15)), 12)


class FindTests(TestCase):
    def one(self, rows, contract_like: bool | None = None, known: date = TODAY) -> Plan:
        found = find(rows, known, contract_like)
        self.assertEqual(len(found), 1, found)
        return found[0].plan

    def test_rent_on_the_first_bank_day(self):
        self.assertEqual(self.one(monthly(1, -95000)), Plan(-95000, 1, date(2026, 12, 1)))

    def test_a_salary_at_the_end_of_the_month_is_the_same_after_a_bonus(self):
        rows = monthly(31, [410000, 250000, 250000, 250000], last=date(2026, 10, 1), before=True)
        self.assertEqual(self.one(rows, True), Plan(250000, 1, date(2026, 11, 30)))

    def test_every_other_interval(self):
        for every, times in ((2, 3), (3, 3), (6, 2), (12, 2)):
            rows = payments(*((add_months(date(2026, 10, 12), -every * step), -4800) for step in range(times)))
            self.assertEqual(self.one(rows), Plan(-4800, every, add_months(date(2026, 10, 12), every)), every)
            self.assertEqual(find(rows[1:], TODAY, None), [], every)

    def test_varying_amounts_need_more_or_a_category(self):
        rows = monthly(15, [-8700, -9100, -7900])
        self.assertEqual(find(rows, TODAY, None), [])
        self.assertEqual(self.one(rows, True).cents, -8700)
        self.assertEqual(find(monthly(15, [-8700, -9100, -7900, -8100]), TODAY, False), [])
        self.assertEqual(self.one(monthly(15, [-8700, -9100, -7900, -8100])).cents, -8700)

    def test_purchases_are_not_a_contract(self):
        weekly = payments(*((TODAY - timedelta(days=7 * week), -5000 - 37 * week) for week in range(30)))
        self.assertEqual(find(weekly, TODAY, None), [])

    def test_thousands_of_purchases_are_told_from_the_one_contract_among_them(self):
        """Ten years at one supermarket: whoever tries every purchase as the start of a contract takes minutes."""
        purchases = [(TODAY - timedelta(days=number // 2), -2000 - number % 700) for number in range(6000)]
        membership = [(p.day, p.cents) for p in monthly(10, -499, 24)]
        with patch.object(recurring, "_chain", wraps=recurring._chain) as chain:
            self.assertEqual(self.one(payments(*purchases, *membership)).cents, -499)
        self.assertLess(chain.call_count, 100)

    def test_two_contracts_with_one_payee(self):
        rows = payments(*((p.day, p.cents) for p in monthly(5, -999) + monthly(5, -999) + monthly(20, -2540)))
        self.assertEqual([found.plan.cents for found in find(rows, TODAY, None)], [-2540, -999, -999])

    def test_what_has_ended_is_not_found(self):
        self.assertEqual(find(monthly(1, -1500, 12, last=date(2026, 8, 1)), TODAY, True), [])


class FollowTests(TestCase):
    plan = Plan(-5000, 1, date(2026, 9, 10))

    def test_a_price_that_goes_up_stays_with_the_contract(self):
        track = follow(self.plan, monthly(10, [-5900, -5000, -5000, -5000, -4200]))
        self.assertEqual(sorted(track.paid), [-2, -1, 0, 1, 2])
        self.assertEqual(track.cents, -5900)
        self.assertEqual((track.change.before_cents, track.change.on), (-5000, date(2026, 11, 10)))
        self.assertEqual(track.next(TODAY), date(2026, 12, 10))

    def test_what_was_typed_in_counts_until_the_next_payment(self):
        track = follow(Plan(-6000, 1, date(2026, 12, 15)), monthly(10, -5000))
        self.assertEqual((track.cents, track.next(TODAY)), (-6000, date(2026, 12, 15)))
        self.assertEqual(len(track.paid), 6)

    def test_a_late_payment_is_still_expected_for_a_week(self):
        track = follow(self.plan, monthly(10, -5000, 3, last=date(2026, 10, 1)))
        self.assertEqual(track.next(date(2026, 11, 16)), date(2026, 11, 17))
        self.assertEqual(track.next(date(2026, 11, 17)), date(2026, 12, 10))
        self.assertEqual(track.missed(date(2026, 11, 24)), 1)
        self.assertEqual(track.missed(date(2026, 12, 24)), 2)

    def test_payments_that_moved_move_the_expected_day(self):
        moved = follow(
            Plan(250000, 1, date(2026, 9, 15)), monthly(28, 250000, 3, before=True, last=date(2026, 10, 1)), early=True
        )
        self.assertEqual(moved.next(date(2026, 10, 30)).month, 11)
        self.assertGreater(moved.next(date(2026, 10, 30)).day, 22)

    def test_a_single_larger_bill_is_not_the_contract(self):
        rows = payments(*((p.day, p.cents) for p in monthly(10, -5000)), (date(2026, 11, 12), -24000))
        self.assertEqual(follow(self.plan, rows).cents, -5000)

    def test_two_plans_share_a_payee(self):
        rows = payments(*((p.day, p.cents) for p in monthly(10, -5000) + monthly(12, -5600)))
        self.assertEqual({p.cents for p in follow(self.plan, rows, [-5600]).payments}, {-5000})

    def test_without_payments_a_day_that_passed_counts_as_done(self):
        track = follow(Plan(-240000, 12, date(2026, 11, 20)), [])
        self.assertEqual(track.next(TODAY), date(2027, 11, 22))
        self.assertEqual(track.missed(TODAY), 0)

    def test_nothing_is_expected_after_the_end(self):
        track = follow(self.plan, monthly(10, -5000))
        until = date(2027, 6, 30)
        self.assertEqual([day.month for day, _ in track.coming(TODAY, until, date(2027, 1, 31))], [12, 1])

    def test_yearly_costs_are_together_in_the_last_month(self):
        yearly = follow(Plan(-60000, 12, date(2027, 3, 1)), payments((date(2026, 3, 2), -60000)))
        self.assertEqual(yearly.set_aside(TODAY, TODAY), 45000)
        self.assertEqual(yearly.set_aside(TODAY, date(2027, 2, 1)), 60000)
        self.assertEqual(yearly.set_aside(date(2026, 3, 3), date(2026, 3, 3)), 5000)
