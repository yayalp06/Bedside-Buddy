"""Verify that existing demo databases gain the meal channel without losing messages."""

from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from backend import Backend, ROOT
from server import initialize


class MealMigrationTests(unittest.TestCase):
    def test_previous_database_preserves_conversations(self):
        schema = (ROOT / "schema.sql").read_text()
        previous = schema.replace(
            "'mood','care','meal','patient','staff'", "'mood','care','patient','staff'"
        )
        self.assertNotEqual(schema, previous)
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            db_path = folder / "demo.sqlite"
            (folder / "schema.sql").write_text(previous)
            shutil.copytree(ROOT / "sources", folder / "sources")
            # Keep the table in its pre-meal format during the original seed.
            with (
                patch("backend.ROOT", folder),
                patch.object(Backend, "_upgrade_family_channels"),
            ):
                initialize(db_path, "test-password-123")
                original = Backend(db_path)
            try:
                patient = original.login("patient-demo", "test-password-123")
                staff = original.login("staff-demo", "test-password-123")
                original.family_permission(patient, "100001", "family-demo", True)
                revision = original.patient_state(patient)["permissions"][0]["revision"]
                original.review_family(
                    staff,
                    "100001",
                    "family-demo",
                    "approved",
                    "Classroom demo",
                    revision,
                )
                revision = original.family_communication(
                    staff, "100001", "family-demo"
                )["revision"]
                original.family_communication(
                    staff,
                    "100001",
                    "family-demo",
                    "care",
                    "Existing care update",
                    revision,
                    send=True,
                )
                with self.assertRaises(sqlite3.IntegrityError):
                    original.family_communication(
                        staff,
                        "100001",
                        "family-demo",
                        "meal",
                        "Prior schema blocks meals",
                        revision,
                        send=True,
                    )
            finally:
                original.close()

            updated = Backend(db_path)
            try:
                staff = updated.login("staff-demo", "test-password-123")
                updated.family_communication(
                    staff,
                    "100001",
                    "family-demo",
                    "meal",
                    "New meal note",
                    revision,
                    send=True,
                )
            finally:
                updated.close()
            reopened = Backend(db_path)
            try:
                family = reopened.login("family-demo", "test-password-123")
                channels = reopened.family_communication(
                    family, "100001", "family-demo"
                )["channels"]
                self.assertEqual(
                    [item["body"] for item in channels["care"]],
                    ["Existing care update"],
                )
                self.assertEqual(
                    [item["body"] for item in channels["meal"]], ["New meal note"]
                )
                self.assertEqual(
                    reopened.db.execute("PRAGMA foreign_key_check").fetchall(), []
                )
            finally:
                reopened.close()
