import subprocess
import sys
import tempfile
import unittest
import warnings
from pathlib import Path
from zipfile import ZipFile


SCRIPT = Path(__file__).resolve().with_name("handoff.py")


class HandoffTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def run_check(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *map(str, args)],
            capture_output=True,
            text=True,
            timeout=10,
        )

    def test_zip_ignores_directory_entries_and_supports_bom(self):
        archive = self.root / "package.zip"
        with ZipFile(archive, "w") as bundle:
            bundle.writestr("docs/", "")
            bundle.writestr("docs/final notes.txt", "ready")
        manifest = self.root / "delivery.txt"
        manifest.write_bytes(b"\xef\xbb\xbfdocs/final notes.txt\r\n\r\n")

        result = self.run_check("zip-list", archive, manifest)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "Findings: 0\n")

    def test_zip_reports_missing_extra_and_duplicate_exact_paths(self):
        archive = self.root / "package.zip"
        with ZipFile(archive, "w") as bundle, warnings.catch_warnings():
            warnings.filterwarnings("ignore", message="Duplicate name:")
            bundle.writestr("docs/Report.txt", "copy 1")
            bundle.writestr("docs/Report.txt", "copy 2")
        manifest = self.root / "delivery.txt"
        manifest.write_text("docs/report.txt\n", encoding="utf-8")

        result = self.run_check("zip-list", archive, manifest)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [
            "Missing from ZIP 'docs/report.txt'.",
            "Extra in ZIP 'docs/Report.txt'.",
            "Duplicate entry 'docs/Report.txt' appears 2 times.",
            "Findings: 3",
        ])

    def test_invalid_zip_returns_an_error(self):
        archive = self.root / "broken.zip"
        archive.write_bytes(b"plain text")
        manifest = self.root / "delivery.txt"
        manifest.touch()

        result = self.run_check("zip-list", archive, manifest)
        self.assertEqual(result.returncode, 2)
        self.assertIn("Check failed", result.stderr)

    def test_excel_reports_positions_of_conversion_risks(self):
        table = self.root / "orders.csv"
        table.write_bytes(
            b'\xef\xbb\xbfitem,tracking,note\r\n'
            b'00042,12345678901234567,"first\r\nsecond"\r\n'
            b'4E05,123456789012345,00082\r\n'
            b'0,BOX-003,unselected\r\n'
        )

        result = self.run_check("excel-ids", table, "item", "tracking")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [
            "Line 2, column 1 ('item') may lose leading zeros.",
            "Line 2, column 2 ('tracking') may lose precision.",
            "Line 4, column 1 ('item') may be converted to scientific notation.",
            "Findings: 3",
        ])

    def test_excel_requires_an_unambiguous_column_and_matching_row_width(self):
        table = self.root / "orders.csv"
        for data in ["id,id\n45,46\n", "name\n45\n", "id,note\n45\n"]:
            with self.subTest(data=data):
                table.write_text(data, encoding="utf-8")
                result = self.run_check("excel-ids", table, "id")
                self.assertEqual(result.returncode, 2)
                self.assertIn("Check failed", result.stderr)

    def test_file_gaps_reports_missing_ends_duplicates_and_extras(self):
        for name in ("scan-003.txt", "scan-3.txt", "scan-5.txt", "scan-0.txt", "notes.txt"):
            (self.root / name).touch()
        (self.root / "scan-001.txt").mkdir()

        result = self.run_check("file-gaps", self.root, "scan-{}.txt", 1, 7)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("Number 0 is outside 1-7.", result.stdout)
        self.assertIn("Duplicate number 3 in 'scan-003.txt', 'scan-3.txt'.", result.stdout)
        self.assertIn("Missing numbers 1-2.", result.stdout)
        self.assertIn("Missing number 4.", result.stdout)
        self.assertIn("Missing numbers 6-7.", result.stdout)
        self.assertIn("Findings: 5", result.stdout)

    def test_file_gaps_compacts_a_large_empty_range(self):
        result = self.run_check("file-gaps", self.root, "scan-{}.txt", 1, 1_000_000_000)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout, "Missing numbers 1-1000000000.\nFindings: 1\n")

    def test_file_gaps_accepts_complete_series_and_literal_pattern(self):
        (self.root / "scan (01).txt").touch()
        (self.root / "scan (02).txt").touch()
        result = self.run_check("file-gaps", self.root, "scan ({}).txt", 1, 2)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "Findings: 0\n")
