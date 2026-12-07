from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile, ZipInfo

from _release import ReleaseError, allowed_source_path, forbidden_path, safe_member, source_files
from scan_secrets import scan_blob
from verify_release import check_archive, check_dependency_files


class ReleaseToolTests(unittest.TestCase):
    def test_safe_relative_paths(self):
        for name in ("README.md", ".env.example", ".github/workflows/tests.yml", "docs/screenshots/home-mobile.jpg"):
            self.assertTrue(safe_member(name), name)
        for name in ("", "/etc/passwd", "../.env", "docs/../../.env", "C:/secrets", "a\\b", "a//b", "a/./b", "docs/x\n.env"):
            self.assertFalse(safe_member(name), repr(name))

    def test_runtime_and_credentials_are_blocked(self):
        for name in (".env", ".env.production", "db.sqlite3", "blog/db.sqlite3-wal", "config/private.pem", "media/file.jpg", "outputs/report.txt", "work/private.txt", "blog/__pycache__/a.pyc", "docs/credentials.json"):
            self.assertTrue(forbidden_path(name), name)
        self.assertTrue(allowed_source_path(".env.example"))
        self.assertTrue(allowed_source_path("docs/screenshots/home-mobile.jpg"))
        self.assertFalse(allowed_source_path("unrelated-private-notes.txt"))

    def test_high_confidence_secret_patterns_only_expose_location(self):
        cases = {
            "github-token": "ghp_" + "A" * 36,
            "openai-api-key": "sk-proj-" + "B" * 40,
            "aws-access-key": "AKIA" + "C" * 16,
            "google-api-key": "AIza" + "D" * 35,
            "slack-token": "xoxb-" + "E" * 30,
            "private-key": "-----BEGIN " + "PRIVATE KEY-----",
        }
        for rule, secret in cases.items():
            with self.subTest(rule=rule):
                findings = scan_blob("docs/accidental.txt", ("first line\n" + secret).encode())
                self.assertTrue(any(finding.rule == rule and finding.line == 2 for finding in findings))
                self.assertNotIn(secret, repr(findings))

    def test_local_secret_comparison_also_works_for_binary(self):
        secret = b"synthetic-local-secret-1234567890"
        findings = scan_blob("docs/screenshot.jpg", b"\0\n" + secret, [secret])
        self.assertEqual(findings[0].rule, "local-environment-secret")
        self.assertEqual(findings[0].line, 2)

    def test_test_passwords_and_env_references_are_not_false_positives(self):
        data = b'PASSWORD = "Synthetic-test-password-123!"\nSECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")\n'
        self.assertEqual(scan_blob("blog/tests/base.py", data), [])

    def test_source_walk_ignores_local_data(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "README.md").write_text("source")
            (root / ".env").write_text("private")
            (root / "work").mkdir()
            (root / "work" / "private.txt").write_text("private")
            (root / "blog").mkdir()
            (root / "blog" / "models.py").write_text("source")
            (root / "blog" / "__pycache__").mkdir()
            (root / "blog" / "__pycache__" / "cache.pyc").write_bytes(b"cache")
            self.assertEqual(source_files(root), ["README.md", "blog/models.py"])

    def test_archive_rejects_traversal_secrets_and_symlinks(self):
        for name, linked in (("../.env", False), (".env", False), ("docs/link.txt", True)):
            with self.subTest(name=name), TemporaryDirectory() as directory:
                path = Path(directory) / "bad.zip"
                with ZipFile(path, "w") as archive:
                    info = ZipInfo(name)
                    info.create_system = 3
                    info.external_attr = (0o120777 if linked else 0o100644) << 16
                    archive.writestr(info, b"synthetic data")
                with self.assertRaises(ReleaseError):
                    check_archive(path)

    def test_dependency_lock_requires_exact_django52_pins(self):
        good = {"requirements.txt": b"Django>=5.2.8,<5.3\nPillow>=12,<13\n", "requirements-lock.txt": b"Django==5.2.20\nPillow==12.3.0\n"}
        check_dependency_files(good.__getitem__)
        for content in (b"Django==6.0\n", b"Django>=5.2\n", b"Django==5.2.20\n"):
            with self.subTest(lock=content):
                broken = dict(good, **{"requirements-lock.txt": content})
                with self.assertRaises(ReleaseError):
                    check_dependency_files(broken.__getitem__)


if __name__ == "__main__":
    unittest.main(verbosity=2)
