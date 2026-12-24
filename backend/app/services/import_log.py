"""What became of the files that were read in."""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.money import ROW_ERROR, ROW_SKIPPED, FileImport, ImportRow, MoneyAccount
from app.models.user import User
from app.schemas.money import ImportDetail, ImportRead, ImportRowRead
from app.services.import_service import counts_of
from app.services.ledger import Ledger
from app.services.money_access import MoneyAccess, readable

SHOWN = 200


class ImportLog:
    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user
        self.access = MoneyAccess(db, user)

    def files(self, account_id: int | None = None) -> list[ImportRead]:
        """The newest first, those that were undone too."""
        wanted = readable(self.user.id)
        if account_id is not None:
            wanted = MoneyAccount.id == self.access.get_readable(account_id).id
        return self._read(
            list(
                self.db.scalars(
                    select(FileImport)
                    .join(MoneyAccount, MoneyAccount.id == FileImport.account_id)
                    .options(selectinload(FileImport.account), selectinload(FileImport.user))
                    .where(wanted)
                    .order_by(FileImport.id.desc())
                    .limit(SHOWN)
                )
            )
        )

    def one(self, file_import: FileImport) -> ImportRead:
        return self._read([file_import])[0]

    def detail(self, import_id: int) -> ImportDetail:
        """With every line that made no booking, and why."""
        file_import = self.access.get_import(import_id)
        rows = self.db.scalars(
            select(ImportRow)
            .where(ImportRow.import_id == import_id, ImportRow.status.in_((ROW_SKIPPED, ROW_ERROR)))
            .order_by(ImportRow.line)
        )
        return ImportDetail(
            done=self.one(file_import),
            left_out=[
                ImportRowRead(
                    id=row.id, line=row.line, status=row.status, reason=row.reason, text=(row.content or {})["text"]
                )
                for row in rows
            ],
        )

    def _read(self, imports: list[FileImport]) -> list[ImportRead]:
        counts = counts_of(self.db, [file_import.id for file_import in imports])
        ledger = Ledger(self.db, {file_import.account_id: file_import.account for file_import in imports}.values())
        found = []
        for file_import in imports:
            balance, missing = ledger.check(file_import.account_id, file_import.id)
            found.append(
                ImportRead(
                    id=file_import.id,
                    account_id=file_import.account_id,
                    file_name=file_import.file_name,
                    format=file_import.format,
                    by=file_import.user.display_name,
                    created_at=file_import.created_at,
                    undone_at=file_import.undone_at,
                    first_day=file_import.first_day,
                    last_day=file_import.last_day,
                    balance=balance,
                    missing_cents=missing,
                    **vars(counts[file_import.id]),
                )
            )
        return found
