import json
import tempfile
import unittest
from pathlib import Path

from env_audit import audit_env, main, parse_env_file


class EnvAuditTests(unittest.TestCase):
    def test_parse_handles_quotes_comments_and_duplicates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text(
                "\n".join(
                    [
                        "# comment",
                        "export PORT=8080 # inline comment",
                        'SECRET="abc#123"',
                        "PORT=9090",
                    ]
                ),
                encoding="utf-8",
            )
            entries, duplicates = parse_env_file(env_file)
            self.assertEqual(entries["PORT"], "9090")
            self.assertEqual(entries["SECRET"], "abc#123")
            self.assertEqual(duplicates, ["PORT"])

    def test_audit_detects_missing_extra_empty_and_placeholders(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env_file = root / ".env"
            example_file = root / ".env.example"

            example_file.write_text("API_KEY=\nDATABASE_URL=\nPORT=3000\n", encoding="utf-8")
            env_file.write_text(
                "API_KEY=your_api_key_here\nPORT=\nDEBUG_FLAG=true\n",
                encoding="utf-8",
            )

            report = audit_env(env_file, example_file)
            self.assertEqual(report.missing_keys, ["DATABASE_URL"])
            self.assertEqual(report.extra_keys, ["DEBUG_FLAG"])
            self.assertEqual(report.empty_keys, ["PORT"])
            self.assertEqual(report.placeholder_keys, ["API_KEY"])
            self.assertTrue(report.has_errors)
            self.assertTrue(report.has_warnings)

    def test_cli_json_and_strict_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env_file = root / ".env"
            example_file = root / ".env.example"

            example_file.write_text("HOST=\n", encoding="utf-8")
            env_file.write_text("HOST=localhost\nUNUSED=1\n", encoding="utf-8")

            # Extra key is only a warning unless --strict is passed
            exit_normal = main(["--env", str(env_file), "--example", str(example_file), "--json"])
            exit_strict = main(
                ["--env", str(env_file), "--example", str(example_file), "--strict"]
            )
            self.assertEqual(exit_normal, 0)
            self.assertEqual(exit_strict, 1)

            # Confirm valid JSON output structure
            report = audit_env(env_file, example_file)
            serialized = json.dumps(report.__dict__)
            self.assertIn("UNUSED", serialized)


if __name__ == "__main__":
    unittest.main()
