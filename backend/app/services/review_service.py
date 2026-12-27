"""What waits for an answer: lines in doubt, bookings without a category, and gaps."""

from collections import Counter, defaultdict
from datetime import date, timedelta

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, selectinload

from app.models.money import ROW_DOUBT, Booking, FileImport, ImportRow, MoneyAccount
from app.models.user import User
from app.schemas.money import DoubtRead, GapRead, ReviewRead, UnsortedRead
from app.services.booking_service import read_booking
from app.services.categories import BUILT_IN, EXPENSE, TRANSFER
from app.services.ledger import Gap, Ledger
from app.services.money_access import MoneyAccess, readable
from app.services.sorting import by_hand

# Who starts with years of old files need not sort all of them: only payees that still matter
STILL_MATTERS = timedelta(days=400)
SHOWN = 50
SUGGESTIONS = 3
_COMMON = {True: ("groceries", "household", "leisure"), False: ("other_income", "transfer", "salary")}


class ReviewService:
    def __init__(self, db: Session, user: User, today: date):
        self.db = db
        self.user_id = user.id
        self.today = today
        self.access = MoneyAccess(db, user)
        self._mine = select(MoneyAccount.id).where(readable(user.id))

    def _doubts(self):
        return (
            select(ImportRow)
            .join(FileImport, FileImport.id == ImportRow.import_id)
            .where(
                ImportRow.status == ROW_DOUBT,
                FileImport.undone_at.is_(None),
                FileImport.account_id.in_(self._mine),
                MoneyAccount.archived_at.is_(None),
            )
            .join(MoneyAccount, MoneyAccount.id == FileImport.account_id)
        )

    def _payees(self):
        """One row for each payee without a category; without a recognisable name every booking is its own."""
        payee = case((Booking.payee_key != "", Booking.payee_key), else_=func.printf("#%d", Booking.id))
        return (
            select(payee.label("payee"), func.count().label("count"), func.sum(Booking.amount_cents).label("cents"))
            .join(MoneyAccount, MoneyAccount.id == Booking.account_id)
            .where(
                readable(self.user_id),
                MoneyAccount.archived_at.is_(None),
                Booking.category.is_(None),
                Booking.removed_at.is_(None),
            )
            .group_by(payee)
            .having(func.max(Booking.booked_on) >= self.today - STILL_MATTERS)
        )

    def _gaps(self) -> list[tuple[int, Gap]]:
        accounts = list(self.db.scalars(select(MoneyAccount).where(MoneyAccount.id.in_(self._mine))))
        ledger = Ledger(self.db, accounts)
        return [
            (account.id, gap) for account in accounts if account.archived_at is None for gap in ledger.gaps(account.id)
        ]

    def total(self) -> int:
        doubts = self.db.scalar(select(func.count()).select_from(self._doubts().subquery()))
        payees = self.db.scalar(select(func.count()).select_from(self._payees().subquery()))
        return doubts + payees + len(self._gaps())

    def read(self) -> ReviewRead:
        doubts = [
            DoubtRead(
                row_id=row.id,
                account_id=row.file_import.account_id,
                file_name=row.file_import.file_name,
                booked_on=row.content["booked_on"],
                amount_cents=row.content["amount_cents"],
                counterparty=row.content["counterparty"],
                purpose=row.content["purpose"],
                resembles=read_booking(row.booking, self.user_id),
            )
            for row in self.db.scalars(
                self._doubts()
                .options(selectinload(ImportRow.booking), selectinload(ImportRow.file_import))
                .order_by(ImportRow.id)
            )
        ]
        payees = self.db.execute(self._payees()).all()
        payees.sort(key=lambda row: (-abs(row.cents), row.payee))
        unsorted = self._unsorted([row.payee for row in payees[:SHOWN]])
        gaps = [GapRead(account_id=account_id, **vars(gap)) for account_id, gap in self._gaps()]
        return ReviewRead(
            doubts=doubts,
            unsorted=unsorted,
            gaps=gaps,
            more=max(0, len(payees) - SHOWN),
            total=len(doubts) + len(payees) + len(gaps),
        )

    def _household(self) -> set[str]:
        """What a payment within the household says without the IBAN of both accounts: a first name or an account."""
        people = self.db.scalars(select(User.display_name))
        accounts = self.db.scalars(select(MoneyAccount.name).where(MoneyAccount.id.in_(self._mine)))
        first_names = {name.split()[0].casefold() for name in people if name.strip()}
        return first_names | {" ".join(name.casefold().split()) for name in accounts}

    def _unsorted(self, payees: list[str]) -> list[UnsortedRead]:
        keys = [payee for payee in payees if not payee.startswith("#")]
        single = [int(payee[1:]) for payee in payees if payee.startswith("#")]
        bookings: dict[str, list[Booking]] = defaultdict(list)
        for booking in self.db.scalars(
            select(Booking)
            .options(selectinload(Booking.trade), selectinload(Booking.shared))
            .where(
                Booking.account_id.in_(self._mine),
                Booking.category.is_(None),
                Booking.removed_at.is_(None),
                Booking.payee_key.in_(keys) | Booking.id.in_(single),
            )
            .order_by(Booking.booked_on.desc(), Booking.id.desc())
        ):
            bookings[booking.payee_key or f"#{booking.id}"].append(booking)
        suggest = _Suggestions(by_hand(self.db, readable(self.user_id)), self._household())
        return [
            UnsortedRead(
                payee=payee,
                booking_ids=[booking.id for booking in bookings[payee]],
                count=len(bookings[payee]),
                sum_cents=sum(booking.amount_cents for booking in bookings[payee]),
                latest=read_booking(bookings[payee][0], self.user_id),
                **suggest.of(bookings[payee][0]),
            )
            for payee in payees
        ]


class _Suggestions:
    """From what the person sees sorted by hand: the same payee, someone of the household,
    a payee with the same first word, then what is chosen most often."""

    def __init__(self, choices: dict[str, Counter[str]], household: set[str]):
        self.choices = choices
        self.household = household
        self.first_words: dict[str, Counter[str]] = defaultdict(Counter)
        self.all: Counter[str] = Counter()
        for payee, counts in choices.items():
            self.first_words[payee.split()[0]].update(counts)
            self.all.update(counts)

    def _at_home(self, payee: str) -> bool:
        words = payee.casefold().split()
        return " ".join(words) in self.household or not self.household.isdisjoint(words)

    def of(self, booking: Booking) -> dict[str, object]:
        spent = booking.amount_cents < 0
        found: list[str] = []
        if booking.payee_key:
            found += [key for key, _ in self.choices.get(booking.payee_key, Counter()).most_common()]
            if self._at_home(booking.counterparty):
                found.append(TRANSFER)
            found += [key for key, _ in self.first_words.get(booking.payee_key.split()[0], Counter()).most_common()]
        guess = found[0] if found else None
        # Own categories are not in BUILT_IN; they are mostly for expenses
        found += [key for key, _ in self.all.most_common() if (BUILT_IN.get(key, EXPENSE) == EXPENSE) == spent]
        return {"guess": guess, "suggestions": list(dict.fromkeys([*found, *_COMMON[spent]]))[:SUGGESTIONS]}
