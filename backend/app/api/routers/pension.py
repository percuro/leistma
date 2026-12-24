"""Old age: what there will be a month, and what somebody typed in for it. Changes are always one's own."""

from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_user
from app.api.dependencies.clock import get_today
from app.db.database import get_db
from app.models.pension import PensionProvision, PensionScenario, PensionStatement
from app.models.user import User
from app.schemas.pension import PensionRead, ProfileUpdate, ProvisionWrite, ScenarioWrite, StatementWrite
from app.services.pension_service import PensionService

router = APIRouter()


def _service(
    user: User = Depends(require_user), db: Session = Depends(get_db), today: date = Depends(get_today)
) -> PensionService:
    return PensionService(db, user, today)


@router.get("", response_model=PensionRead)
def read_pension(person_id: int | None = None, service: PensionService = Depends(_service)):
    """Somebody else's only if they show it, and then without what it was made from."""
    return service.read(person_id)


@router.patch("/profile", response_model=PensionRead)
def change_profile(data: ProfileUpdate, service: PensionService = Depends(_service)):
    service.change_profile(data)
    return service.read()


@router.put("/statements", response_model=PensionRead)
def write_statement(data: StatementWrite, service: PensionService = Depends(_service)):
    service.write_statement(data)
    return service.read()


@router.delete("/statements/{statement_id}", response_model=PensionRead)
def remove_statement(statement_id: int, service: PensionService = Depends(_service)):
    service.remove(PensionStatement, statement_id)
    return service.read()


@router.post("/provisions", response_model=PensionRead)
def add_provision(data: ProvisionWrite, service: PensionService = Depends(_service)):
    service.add_provision(data)
    return service.read()


@router.put("/provisions/{provision_id}", response_model=PensionRead)
def change_provision(provision_id: int, data: ProvisionWrite, service: PensionService = Depends(_service)):
    service.change_provision(provision_id, data)
    return service.read()


@router.delete("/provisions/{provision_id}", response_model=PensionRead)
def remove_provision(provision_id: int, service: PensionService = Depends(_service)):
    service.remove(PensionProvision, provision_id)
    return service.read()


@router.post("/scenarios", response_model=PensionRead)
def add_scenario(data: ScenarioWrite, service: PensionService = Depends(_service)):
    service.add_scenario(data)
    return service.read()


@router.put("/scenarios/{scenario_id}", response_model=PensionRead)
def change_scenario(scenario_id: int, data: ScenarioWrite, service: PensionService = Depends(_service)):
    service.change_scenario(scenario_id, data)
    return service.read()


@router.delete("/scenarios/{scenario_id}", response_model=PensionRead)
def remove_scenario(scenario_id: int, service: PensionService = Depends(_service)):
    service.remove(PensionScenario, scenario_id)
    return service.read()
