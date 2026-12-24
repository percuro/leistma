"""Categories of the household and rules for sorting."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.money import CategoryCreate, CategoryRead, CategoryUpdate, RuleCreate, RuleCreated, RuleRead
from app.services.sorting_rule_service import SortingRuleService

router = APIRouter()


def _service(user: User = Depends(require_user), db: Session = Depends(get_db)) -> SortingRuleService:
    return SortingRuleService(db, user)


@router.get("/categories", response_model=list[CategoryRead])
def list_categories(service: SortingRuleService = Depends(_service)):
    return service.categories()


@router.post("/categories", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
def add_category(data: CategoryCreate, service: SortingRuleService = Depends(_service)):
    """Everybody in the household sees its name."""
    return service.add_category(data)


@router.patch("/categories/{key}", response_model=CategoryRead)
def change_category(key: str, data: CategoryUpdate, service: SortingRuleService = Depends(_service)):
    return service.change_category(key, data)


@router.get("/rules", response_model=list[RuleRead])
def list_rules(service: SortingRuleService = Depends(_service)):
    return service.rules()


@router.post("/rules", response_model=RuleCreated)
def add_rule(data: RuleCreate, service: SortingRuleService = Depends(_service)):
    return service.add_rule(data)


@router.delete("/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(rule_id: int, service: SortingRuleService = Depends(_service)):
    service.delete_rule(rule_id)
