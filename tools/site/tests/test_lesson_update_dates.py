"""Verify public date handling independently of the production repository."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location(
    "lesson_prepare", ROOT / "tools/site/prepare_site.py")
PREPARE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = PREPARE
SPEC.loader.exec_module(PREPARE)


class LessonDateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Date Test")
        self.git("config", "user.email", "test@example.invalid")
        self.source = self.root / "lesson.md"
        self.initial = (
            "# Lesson\n\n> **Working draft:** Human authored.\n\n"
            "An introduction.\n\n## For the Person With FND\n\nLearn something.\n"
        )

    def git(self, *args, date=None):
        env = os.environ.copy()
        if date:
            env.update(GIT_AUTHOR_DATE=date + "T12:00:00+00:00",
                       GIT_COMMITTER_DATE=date + "T12:00:00+00:00")
        subprocess.run(["git", "-C", str(self.root), *args],
                       check=True, capture_output=True, env=env)

    def commit(self, text, date, message):
        self.source.write_text(text, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-qm", message, date=date)

    def test_latest_content_date_ignores_audit_chronology(self):
        self.commit(self.initial, "2026-10-01", "Initial lesson")
        updated = self.initial.replace("Learn something.", "Learn something new.")
        self.commit(updated, "2026-10-05", "Revise Person content")
        audit = updated.replace(
            "> **Working draft:** Human authored.",
            "> **Working draft:** Human authored. Audit 2 completed October 9, 2026."
        ).replace(
            "An introduction.",
            "*Person section editorially approved: October 9, 2026. Clinician section approved: October 8, 2026.*\n\nAn introduction."
        ) + "\n*Last reviewed: October 9, 2026 · Independent clinical review pending*\n"
        self.commit(audit, "2026-10-09", "Record audit only")
        self.assertEqual(PREPARE.lesson_last_updated(self.source, self.root), "2026-10-05")
        self.commit(audit.replace("An introduction.", "A revised introduction."),
                    "2026-10-12", "Revise lesson intro")
        self.assertEqual(PREPARE.lesson_last_updated(self.source, self.root), "2026-10-12")

    def test_rename_does_not_advance_date(self):
        self.commit(self.initial, "2026-10-01", "Initial lesson")
        self.git("mv", "lesson.md", "renamed.md")
        self.git("commit", "-qm", "Rename lesson", date="2026-10-10")
        self.source = self.root / "renamed.md"
        self.assertEqual(PREPARE.lesson_last_updated(self.source, self.root), "2026-10-01")

    def test_header_removes_chronology_but_keeps_public_evidence(self):
        note = "*The Person section was human-authored and approved October 29, 2026; the Clinician section was previously approved, and the Supporter section was human-edited and approved November 3, 2026. Audit 1 corrections were accepted and applied November 4, 2026.*"
        caption = "*Figure 1. Community voice; wording was independently checked November 14, 2026.*"
        source = self.initial.replace("An introduction.", note + "\n\nAn introduction.") + "\n" + caption + "\n"
        body, description = PREPARE.strip_course_header_material(source, self.source, lesson=True)
        self.assertEqual(description, "An introduction.")
        self.assertNotIn(note, body)
        self.assertIn(caption, body)

    def test_initial_draft_has_date(self):
        self.commit(self.initial, "2026-10-01", "Initial lesson")
        self.assertEqual(PREPARE.lesson_last_updated(self.source, self.root), "2026-10-01")


if __name__ == "__main__":
    unittest.main()
