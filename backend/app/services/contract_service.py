"""Contracts of the accounts whose bookings a person reads: writing them down, taking over what was found."""

from datetime import date, datetime, timedelta

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.money import MoneyAccount
from app.models.planning import NOWHERE, Contract
from app.models.user import User
from app.schemas.planning import (
    ContractCreate,
    ContractRead,
    ContractsRead,
    ContractUpdate,
    NoticeRead,
    PaymentRead,
    PriceChange,
    SuggestionRead,
)
from app.services import categories
from app.services.auth_service import utcnow
from app.services.categories import EXPENSE, INCOME, SAVING
from app.services.contract_book import ContractBook, Followed, Suggested, notice_of
from app.services.importing.payee import payee_key
from app.services.ledger import Ledger
from app.services.money_access import MoneyAccess, reads_bookings
from app.services.recurring import ONCE, Payment

MAX_CONTRACTS = 200
# So long before the last day to cancel it is worth a line
SOON = timedelta(days=60)
# Enough for 400 days of a monthly contract: a booking of that time finds its contract among them
_PAYMENTS_SHOWN = 14


def _payment(payment: Payment) -> PaymentRead:
    return PaymentRead(booking_id=payment.id, day=payment.day, amount_cents=payment.cents)


def _latest(payments) -> list[PaymentRead]:
    return [_payment(payment) for payment in reversed(payments[-_PAYMENTS_SHOWN:])]


def _read(followed: Followed, today: date) -> ContractRead:
    contract, change, after_end = followed.contract, followed.new_price, followed.paid_after_end
    notice = notice_of(contract, today) if followed.runs else None
    return ContractRead(
        id=contract.id,
        account_id=contract.account_id,
        name=contract.name,
        amount_cents=followed.cents,
        monthly_cents=followed.monthly_cents,
        every_months=contract.every_months,
        due_on=followed.next_due(),
        next_on=followed.next(),
        category=followed.category,
        category_chosen=contract.category is not None,
        kind=followed.kind,
        is_payday=followed.is_payday,
        is_joint=followed.is_joint,
        reserve=contract.reserve,
        set_aside_cents=followed.set_aside() if contract.reserve != "none" else 0,
        term_ends_on=contract.term_ends_on,
        notice_count=contract.notice_count,
        notice_unit=contract.notice_unit,
        renews_months=contract.renews_months,
        notice=NoticeRead(**vars(notice), soon=notice.by <= today + SOON) if notice else None,
        ends_on=contract.ends_on,
        note=contract.note,
        state="ended" if followed.ended else "rests" if followed.rests else "runs",
        new_price=PriceChange(**vars(change)) if change else None,
        paid_after_end=_payment(after_end) if after_end else None,
        payments=_latest(followed.track.payments),
    )


def _suggestion(suggested: Suggested) -> SuggestionRead:
    return SuggestionRead(
        booking_id=suggested.key,
        account_id=suggested.account_id,
        name=suggested.name,
        amount_cents=suggested.plan.cents,
        every_months=suggested.plan.every,
        next_on=suggested.plan.due_on,
        category=suggested.category,
        payments=_latest(suggested.payments),
        resembles=suggested.resembles.id if suggested.resembles else None,
    )


class ContractService:
    def __init__(self, db: Session, user: User, today: date):
        self.db = db
        self.user_id = user.id
        self.today = today
        self.access = MoneyAccess(db, user)

    # ---------- Reading ----------

    def book(self) -> ContractBook:
        accounts = [account for account in self.access.visible_accounts() if reads_bookings(self.user_id, account)]
        return ContractBook(self.db, accounts, Ledger(self.db, accounts), self.today)

    def read(self) -> ContractsRead:
        book = self.book()
        monthly = {
            kind: sum(followed.monthly_cents for followed in book.followed if followed.runs and followed.kind == kind)
            for kind in (EXPENSE, INCOME, SAVING)
        }
        return ContractsRead(
            contracts=[_read(followed, self.today) for followed in book.followed],
            suggestions=[_suggestion(suggested) for suggested in book.suggestions],
            monthly_costs_cents=-monthly[EXPENSE],
            monthly_income_cents=monthly[INCOME],
            monthly_saving_cents=-monthly[SAVING],
        )

    def _read_one(self, contract: Contract) -> ContractRead:
        return next(_read(followed, self.today) for followed in self.book().followed if followed.contract is contract)

    def _get(self, contract_id: int) -> Contract:
        contract = self.db.get(Contract, contract_id)
        if contract is None or not reads_bookings(self.user_id, contract.account):
            raise AppError(status.HTTP_404_NOT_FOUND, "contract_not_found", "Contract not found")
        return contract

    # ---------- Writing down ----------

    def _account(self, account_id: int, adding: int = 1) -> MoneyAccount:
        account = self.access.get_readable(account_id)
        if not account.has_bookings:
            raise AppError(status.HTTP_409_CONFLICT, "no_bookings_here", "This kind of account has no bookings")
        count = self.db.scalar(select(func.count()).select_from(Contract).where(Contract.account_id == account_id))
        if count + adding > MAX_CONTRACTS:
            raise AppError(
                status.HTTP_409_CONFLICT,
                "too_many_contracts",
                "Too many contracts on this account",
                limit=MAX_CONTRACTS,
            )
        return account

    def _check(self, contract: Contract) -> None:
        if not contract.amount_cents:
            raise AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, "amount_zero", "The amount must not be zero")
        if contract.category is not None:
            categories.ensure_known(self.db, contract.category)
        if contract.every_months == ONCE:
            # One payment has no term, is no payday, and nothing is put aside for it month by month
            contract.reserve = NOWHERE
            contract.is_payday = contract.term_ends_on = contract.ends_on = None

    def create(self, data: ContractCreate) -> ContractRead:
        self._account(data.account_id)
        values = data.model_dump(exclude={"booking_id"})
        # On the calendar of the household: what was paid on an earlier day cannot be a payment planned today
        written_down = datetime.combine(self.today, utcnow().time())
        contract = Contract(**values, payee_key=payee_key(data.name, ""), created_at=written_down)
        if data.booking_id is not None:
            booking = self.access.get_booking(data.booking_id)
            if booking.account_id == data.account_id and booking.payee_key:
                contract.payee_key = booking.payee_key
        self._check(contract)
        # Refused once, wanted now
        for refused in self.db.scalars(
            select(Contract).where(
                Contract.account_id == contract.account_id,
                Contract.payee_key == contract.payee_key,
                Contract.payee_key != "",
                (Contract.amount_cents > 0) == (contract.amount_cents > 0),
                Contract.dismissed_at.is_not(None),
            )
        ):
            self.db.delete(refused)
        self.db.add(contract)
        self.db.commit()
        return self._read_one(contract)

    def update(self, contract_id: int, data: ContractUpdate) -> ContractRead:
        contract = self._get(contract_id)
        values = data.model_dump(exclude_unset=True)
        # These have no empty value
        for name in ("account_id", "name", "amount_cents", "every_months", "due_on"):
            if name in values and values[name] is None:
                del values[name]
        if values.get("account_id", contract.account_id) != contract.account_id:
            self._account(values["account_id"])
        if values.keys() & {"amount_cents", "every_months"} and "due_on" not in values:
            # What is typed in counts from the next payment on, and that is where the plan begins anew
            followed = next(f for f in self.book().followed if f.contract is contract)
            contract.due_on = followed.next_due()
        for name, value in values.items():
            setattr(contract, name, value)
        self._check(contract)
        self.db.commit()
        self.db.refresh(contract)
        return self._read_one(contract)

    def delete(self, contract_id: int) -> None:
        self.db.delete(self._get(contract_id))
        self.db.commit()

    # ---------- What was found ----------

    def accept(self, booking_ids: list[int]) -> list[int]:
        """Those that are still suggested; a contract typed in before gets its payments instead."""
        wanted = [suggested for suggested in self.book().suggestions if suggested.key in set(booking_ids)]
        if not wanted:
            raise AppError(status.HTTP_409_CONFLICT, "suggestion_gone", "This is not suggested any more")
        contracts, linked = [], set()
        for suggested in wanted:
            contract = suggested.resembles
            if contract is not None and contract.id not in linked:
                contract.payee_key = suggested.payee_key
                contract.due_on = suggested.plan.due_on
                linked.add(contract.id)
            else:
                contract = self._contract_from(suggested)
                self.db.add(contract)
            contracts.append(contract)
        for account_id in {contract.account_id for contract in contracts}:
            self._account(account_id, adding=0)
        self.db.commit()
        return [contract.id for contract in contracts]

    def _contract_from(self, suggested: Suggested) -> Contract:
        return Contract(
            account_id=suggested.account_id,
            name=suggested.name,
            payee_key=suggested.payee_key,
            amount_cents=suggested.plan.cents,
            every_months=suggested.plan.every,
            due_on=suggested.plan.due_on,
        )

    def dismiss(self, booking_id: int) -> int:
        """No contract; its payments count as everyday spending and are not suggested again."""
        found = next((suggested for suggested in self.book().suggestions if suggested.key == booking_id), None)
        if found is None:
            raise AppError(status.HTTP_409_CONFLICT, "suggestion_gone", "This is not suggested any more")
        contract = self._contract_from(found)
        contract.dismissed_at = utcnow()
        self.db.add(contract)
        self.db.commit()
        return contract.id
