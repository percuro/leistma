"""Accounts and their balances. Who may see and do what: services/money_access.py."""

from collections import defaultdict
from datetime import date
from decimal import Decimal

from fastapi import status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.money import FROM_FILE, SHARED, Balance, Booking, MoneyAccount, Trade
from app.models.user import User
from app.schemas.money import (
    AccountCreate,
    AccountDetail,
    AccountRead,
    AccountsRead,
    AccountUpdate,
    BalanceCreate,
    BalanceRead,
    CsvMapping,
    GapRead,
    HoldingRead,
    Joined,
    Member,
    StandingRead,
    WealthMonth,
    WealthRead,
)
from app.services.auth_service import utcnow
from app.services.importing.values import read_iban
from app.services.ledger import Ledger
from app.services.money_access import MoneyAccess, reads_bookings
from app.services.outlook_service import forget_accounts
from app.services.sorting import resort_accounts, resort_iban

MAX_ACCOUNTS = 50
MONTHS = 24


def _iban(text: str | None) -> str | None:
    if text is None or not text.strip():
        return None
    iban = read_iban(text)
    if iban is None:
        raise AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, "iban_invalid", "This is not a valid IBAN")
    return iban


def month_ends(today: date, count: int) -> list[date]:
    """The ends of the last months, the oldest first, and today at the end."""
    days = [today]
    for _ in range(count - 1):
        days.append(date.fromordinal(days[-1].replace(day=1).toordinal() - 1))
    return days[::-1]


class MoneyAccountService:
    def __init__(self, db: Session, user: User, today: date):
        self.db = db
        self.user = user
        self.today = today
        self.access = MoneyAccess(db, user)

    # ---------- Reading ----------

    def accounts(self) -> AccountsRead:
        accounts = self.access.visible_accounts()
        ledger = Ledger(self.db, accounts)
        members = self.db.scalars(
            select(User).where(User.deleted_at.is_(None), User.is_active.is_(True)).order_by(User.id)
        )
        return AccountsRead(
            accounts=[self._read(account, ledger) for account in accounts],
            members=[Member(id=member.id, name=member.display_name) for member in members],
        )

    def _read(self, account: MoneyAccount, ledger: Ledger) -> AccountRead:
        standing = ledger.now(account.id)
        reads = reads_bookings(self.user.id, account)
        read = AccountRead(
            id=account.id,
            name=account.name,
            kind=account.kind,
            bank=account.bank,
            owner_id=account.owner_id,
            mine=account.owner_id == self.user.id,
            visibility=account.visibility,
            reads_bookings=reads,
            has_bookings=account.has_bookings,
            archived=account.archived_at is not None,
            standing=StandingRead(amount_cents=standing.amount_cents, known_on=standing.known_on) if standing else None,
        )
        if reads:
            read.iban_hint = account.iban[-4:] if account.iban else None
            read.last_booking_on = ledger.last_booking_day(account.id)
            read.gaps = len(ledger.gaps(account.id))
        return read

    def detail(self, account_id: int) -> AccountDetail:
        account = self.access.get_readable(account_id)
        ledger = Ledger(self.db, [account])
        return AccountDetail(
            account=self._read(account, ledger),
            balances=[
                BalanceRead(id=known.id, day=known.day, amount_cents=known.amount_cents, source=known.source)
                for known in reversed(ledger.known.get(account.id, []))
            ],
            gaps=[GapRead(account_id=account.id, **vars(gap)) for gap in ledger.gaps(account.id)],
            holdings=self._holdings(account),
            csv_mapping=CsvMapping(**account.csv_mapping) if account.csv_mapping else None,
        )

    def _holdings(self, account: MoneyAccount) -> list[HoldingRead]:
        """What the files say about a depot. The purchases stand on the owner's cash account at the
        same bank; only accounts the person reads count, so a private one stays private."""
        if account.kind != "depot":
            return []
        rows = self.db.execute(
            select(Trade, Booking.amount_cents)
            .join(Booking, Booking.id == Trade.booking_id)
            .join(MoneyAccount, MoneyAccount.id == Booking.account_id)
            .where(
                MoneyAccount.owner_id == account.owner_id,
                MoneyAccount.bank == account.bank,
                MoneyAccount.id.in_(self.access.readable_ids()),
                Booking.removed_at.is_(None),
            )
            .order_by(Booking.booked_on, Booking.id)
        )
        shares: dict[str, Decimal] = defaultdict(Decimal)
        paid: dict[str, int] = defaultdict(int)
        names: dict[str, str] = {}
        for trade, cents in rows:
            shares[trade.isin] += Decimal(trade.shares)
            paid[trade.isin] -= cents
            names[trade.isin] = trade.name
        return [
            HoldingRead(isin=isin, name=names[isin], shares=f"{count.normalize():f}", paid_cents=paid[isin])
            for isin, count in shares.items()
            if count != 0
        ]

    def wealth(self) -> WealthRead:
        accounts = self.access.visible_accounts()
        ledger = Ledger(self.db, accounts)
        months: list[WealthMonth] = []
        since: dict[int, date] = {}
        for day in month_ends(self.today, MONTHS):
            total = None
            for account in accounts:
                if account.archived_at is not None and day >= account.archived_at.date():
                    continue
                value = ledger.on(account.id, day)
                if value is not None:
                    total = (total or 0) + value
                    since.setdefault(account.id, day)
            if total is not None:
                months.append(WealthMonth(day=day, total_cents=total))
        current = [account.id for account in accounts if account.archived_at is None]
        standings = [ledger.now(account_id) for account_id in current]
        return WealthRead(
            total_cents=sum(standing.amount_cents for standing in standings if standing is not None),
            months=months,
            joined=[Joined(account_id=account_id, day=day) for account_id, day in since.items() if day > months[0].day],
            unknown=[account_id for account_id, standing in zip(current, standings, strict=True) if standing is None],
        )

    # ---------- Changing ----------

    def create(self, data: AccountCreate) -> AccountRead:
        mine = [account for account in self.access.visible_accounts() if account.owner_id == self.user.id]
        if len(mine) >= MAX_ACCOUNTS:
            raise AppError(
                status.HTTP_409_CONFLICT, "limit_reached", "Too many accounts", limit="accounts", max=MAX_ACCOUNTS
            )
        account = MoneyAccount(
            owner_id=self.user.id,
            name=data.name,
            kind=data.kind,
            bank=data.bank,
            iban=_iban(data.iban),
            visibility=data.visibility,
            position=max((account.position for account in mine), default=0) + 1,
        )
        self.db.add(account)
        self.db.flush()
        if data.balance_cents is not None:
            self._type_in(account, self.today, data.balance_cents)
        resort_iban(self.db, account.iban)
        self.db.commit()
        return self._read(account, Ledger(self.db, [account]))

    def update(self, account_id: int, data: AccountUpdate) -> AccountRead:
        account = self.access.get_owned(account_id)
        given = data.model_fields_set
        if data.name is not None:
            account.name = data.name
        if data.bank is not None:
            account.bank = data.bank
        if data.position is not None:
            account.position = data.position
        if data.archived is not None and data.archived != (account.archived_at is not None):
            account.archived_at = utcnow() if data.archived else None
        if data.owner_id is not None and data.owner_id != account.owner_id:
            self._hand_over(account, data.owner_id)
        before = account.iban
        if "iban" in given:
            account.iban = _iban(data.iban)
        shown_to_others = data.visibility is not None and data.visibility != account.visibility
        if shown_to_others:
            account.visibility = data.visibility
        self.db.flush()
        if account.iban != before:
            resort_iban(self.db, before, account.iban)
        if shown_to_others:
            # Personal rules and what was learned on private accounts stay behind
            resort_accounts(self.db, MoneyAccount.id == account.id)
        self.db.commit()
        return self._read(account, Ledger(self.db, [account]))

    def _hand_over(self, account: MoneyAccount, owner_id: int) -> None:
        """A shared account goes to somebody else, for example before its owner leaves."""
        heir = self.db.get(User, owner_id)
        if heir is None or not heir.is_active or heir.deleted_at is not None:
            raise AppError(status.HTTP_404_NOT_FOUND, "user_not_found", "There is no such person")
        if account.visibility != SHARED:
            raise AppError(status.HTTP_409_CONFLICT, "not_shared", "Only a shared account can be handed over")
        account.owner_id = heir.id

    def set_csv_mapping(self, account_id: int, mapping: CsvMapping | None) -> None:
        account = self.access.get_readable(account_id)
        account.csv_mapping = mapping.model_dump() if mapping is not None else None
        self.db.commit()

    def delete(self, account_id: int) -> None:
        """With every booking, file record and balance."""
        account = self.access.get_owned(account_id)
        iban = account.iban
        forget_accounts(self.db, [account.id])
        self.db.delete(account)
        self.db.flush()
        resort_iban(self.db, iban)
        self.db.commit()

    def add_balance(self, account_id: int, data: BalanceCreate) -> AccountDetail:
        account = self.access.get_readable(account_id)
        if data.day > self.today:
            raise AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, "day_in_future", "This day is still to come")
        self._type_in(account, data.day, data.amount_cents)
        self.db.commit()
        return self.detail(account_id)

    def _type_in(self, account: MoneyAccount, day: date, cents: int) -> None:
        # Twice for one day: the second corrects the first
        self.db.execute(
            delete(Balance).where(Balance.account_id == account.id, Balance.day == day, Balance.source != FROM_FILE)
        )
        self.db.add(Balance(account_id=account.id, day=day, amount_cents=cents, source="manual", created_at=utcnow()))

    def delete_balance(self, account_id: int, balance_id: int) -> AccountDetail:
        account = self.access.get_readable(account_id)
        balance = self.db.get(Balance, balance_id)
        if balance is None or balance.account_id != account.id:
            raise AppError(status.HTTP_404_NOT_FOUND, "balance_not_found", "Balance not found")
        if balance.source == FROM_FILE:
            raise AppError(status.HTTP_409_CONFLICT, "balance_from_file", "This balance goes with its file: undo that")
        self.db.delete(balance)
        self.db.commit()
        return self.detail(account_id)
