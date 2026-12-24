"""The categories of the household and its rules ("always sort this payee there")."""

from fastapi import status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.money import SHARED, Booking, MoneyAccount, OwnCategory, SortingRule
from app.models.user import User
from app.schemas.money import (
    CategoryCreate,
    CategoryRead,
    CategoryUpdate,
    RuleCreate,
    RuleCreated,
    RuleRead,
)
from app.services import categories
from app.services.auth_service import utcnow
from app.services.money_access import MoneyAccess, readable
from app.services.sorting import resort_accounts

MAX_CATEGORIES = 40
MAX_RULES = 300


def _limit(what: str, most: int) -> AppError:
    return AppError(status.HTTP_409_CONFLICT, "limit_reached", f"Too many {what}", limit=what, max=most)


class SortingRuleService:
    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user
        self.access = MoneyAccess(db, user)

    # ---------- Categories ----------

    def categories(self) -> list[CategoryRead]:
        counts = dict(
            self.db.execute(
                select(Booking.category, func.count())
                .join(MoneyAccount, MoneyAccount.id == Booking.account_id)
                .where(readable(self.user.id), Booking.removed_at.is_(None))
                .group_by(Booking.category)
            ).all()
        )
        built_in = [
            CategoryRead(key=key, kind=kind, name=None, archived=False, count=counts.get(key, 0))
            for key, kind in categories.BUILT_IN.items()
        ]
        own = [self._read_category(category, counts) for category in self._own()]
        return built_in + own

    def _own(self) -> list[OwnCategory]:
        return sorted(self.db.scalars(select(OwnCategory)), key=lambda category: category.name.casefold())

    @staticmethod
    def _read_category(category: OwnCategory, counts: dict[str | None, int]) -> CategoryRead:
        key = categories.own_key(category)
        return CategoryRead(
            key=key,
            kind=category.kind,
            name=category.name,
            archived=category.archived_at is not None,
            count=counts.get(key, 0),
        )

    def _ensure_free(self, name: str, besides: int | None = None) -> None:
        if any(other.name.casefold() == name.casefold() and other.id != besides for other in self._own()):
            raise AppError(status.HTTP_409_CONFLICT, "name_taken", "There is a category with this name")

    def add_category(self, data: CategoryCreate) -> CategoryRead:
        if len(self._own()) >= MAX_CATEGORIES:
            raise _limit("categories", MAX_CATEGORIES)
        self._ensure_free(data.name)
        category = OwnCategory(name=data.name, kind=data.kind)
        self.db.add(category)
        self.db.commit()
        return self._read_category(category, {})

    def change_category(self, key: str, data: CategoryUpdate) -> CategoryRead:
        category = categories.get_own(self.db, key)
        if data.name is not None:
            self._ensure_free(data.name, besides=category.id)
            category.name = data.name
        if data.archived is not None:
            category.archived_at = utcnow() if data.archived else None
        self.db.commit()
        return next(read for read in self.categories() if read.key == key)

    # ---------- Rules ----------

    def _rules(self) -> list[SortingRule]:
        """Those of the household and the person's own; other people's personal rules stay theirs."""
        mine = or_(SortingRule.owner_id.is_(None), SortingRule.owner_id == self.user.id)
        return list(self.db.scalars(select(SortingRule).where(mine).order_by(SortingRule.words, SortingRule.id)))

    @staticmethod
    def _read(rule: SortingRule) -> RuleRead:
        return RuleRead(id=rule.id, words=rule.words, category=rule.category, shared=rule.owner_id is None)

    def rules(self) -> list[RuleRead]:
        return [self._read(rule) for rule in self._rules()]

    def add_rule(self, data: RuleCreate) -> RuleCreated:
        """The same words again change the rule that is there."""
        categories.ensure_known(self.db, data.category)
        rules = self._rules()
        words = " ".join(data.words.split())
        owner_id = None if data.shared else self.user.id
        same = (rule for rule in rules if rule.owner_id == owner_id and rule.words.casefold() == words.casefold())
        rule = next(same, None)
        if rule is None:
            if len(rules) >= MAX_RULES:
                raise _limit("rules", MAX_RULES)
            rule = SortingRule(owner_id=owner_id, words=words)
            self.db.add(rule)
        rule.category = data.category
        self.db.flush()
        changed = self._apply(rule)
        self.db.commit()
        return RuleCreated(rule=self._read(rule), sorted=changed)

    def delete_rule(self, rule_id: int) -> None:
        rule = next((rule for rule in self._rules() if rule.id == rule_id), None)
        if rule is None:
            raise AppError(status.HTTP_404_NOT_FOUND, "rule_not_found", "There is no such rule")
        self.db.delete(rule)
        self.db.flush()
        self._apply(rule)
        self.db.commit()

    def _apply(self, rule: SortingRule) -> int:
        """Sorts what the rule is about anew; returns how many bookings the person sees change."""
        if rule.owner_id is None:
            changed = resort_accounts(self.db)
        else:
            changed = resort_accounts(
                self.db, MoneyAccount.owner_id == rule.owner_id, MoneyAccount.visibility != SHARED
            )
        return sum(changed[account_id] for account_id in self.access.readable_ids())
