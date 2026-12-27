"""The migrations build the schema the models describe, on an empty database and back."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from app.db.database import Base
from tests.migration_support import alembic


class MigrationTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "app.db"

    def query(self, sql: str) -> list[tuple]:
        connection = sqlite3.connect(self.path)
        try:
            return connection.execute(sql).fetchall()
        finally:
            connection.close()

    def tables(self) -> set[str]:
        rows = self.query("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")
        return {name for (name,) in rows}

    def test_upgrade_creates_every_table_of_the_models(self):
        alembic(self.path, "upgrade", "head")
        self.assertEqual(self.tables() - {"alembic_version"}, set(Base.metadata.tables))

    def test_existing_data_survives_the_new_tables(self):
        alembic(self.path, "upgrade", "0001")
        before = self.tables() - {"alembic_version"}
        connection = sqlite3.connect(self.path)
        # One row each, whatever the columns mean: the migrations after 0001 must not care
        connection.execute("PRAGMA ignore_check_constraints = ON")
        for table in before:
            columns = [row for row in connection.execute(f'PRAGMA table_info("{table}")') if row[3] or row[5]]
            names = ", ".join(f'"{row[1]}"' for row in columns)
            values = [1 if "INT" in row[2] or row[2] == "BOOLEAN" else "2026-12-01" for row in columns]
            connection.execute(f'INSERT INTO "{table}" ({names}) VALUES ({", ".join("?" * len(values))})', values)
        connection.commit()
        connection.close()
        rows = {table: self.query(f'SELECT * FROM "{table}"') for table in before}
        for revision, action in (("head", "upgrade"), ("0001", "downgrade")):
            alembic(self.path, action, revision)
            self.assertEqual({table: self.query(f'SELECT * FROM "{table}"') for table in before}, rows)

    def test_downgrade_removes_everything(self):
        alembic(self.path, "upgrade", "head")
        alembic(self.path, "downgrade", "base")
        self.assertEqual(self.tables(), {"alembic_version"})


if __name__ == "__main__":
    unittest.main()
