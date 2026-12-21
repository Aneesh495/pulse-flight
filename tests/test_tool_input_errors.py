"""The viability checker and negative-control tool report bad inputs without a traceback."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def run(tool, *args):
    return subprocess.run(
        [sys.executable, str(ROOT / "tools" / tool), *map(str, args)],
        cwd=ROOT, capture_output=True, text=True, timeout=60,
    )


class ToolInputErrorTests(unittest.TestCase):
    def test_missing_arguments_print_usage(self):
        for tool in ("check_viable.py", "negative.py"):
            with self.subTest(tool=tool):
                result = run(tool)
                self.assertEqual(result.returncode, 2)
                self.assertIn("usage:", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_help_exits_successfully(self):
        for tool in ("check_viable.py", "negative.py"):
            with self.subTest(tool=tool):
                result = run(tool, "--help")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("usage:", result.stdout)

    def test_missing_inputs_are_reported_on_one_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "absent"
            result = run("check_viable.py", missing)
            self.assertEqual(result.returncode, 1)
            self.assertTrue(result.stderr.startswith(f"check_viable: cannot check {missing}:"), result.stderr)
            self.assertNotIn("Traceback", result.stderr)

            result = run("negative.py", missing)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stderr.strip(), f"negative: evidence bundle not found: {missing}")

            result = run("negative.py", tmp)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stderr.strip(), f"negative: {tmp} is not an evidence bundle (no run.json)")
            self.assertNotIn("Traceback", result.stderr)

    def test_manifest_without_packages_explains_the_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run("package.py", "manifest", tmp)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(result.stderr.strip(), "package: missing package assets")
            self.assertFalse((Path(tmp) / "SHA256SUMS").exists())

    def test_valid_viability_proof_still_checks(self):
        proof = ROOT / "build" / "viability.json"
        if not proof.is_file():
            self.skipTest("build/viability.json is produced by make viable")
        result = run("check_viable.py", proof)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("states", result.stdout)


if __name__ == "__main__":
    unittest.main()
