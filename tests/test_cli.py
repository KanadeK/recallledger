import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from recallledger.cli import main


class CliWorkflowTests(unittest.TestCase):
    def test_checked_in_examples_produce_exact_and_candidate_matches(self):
        project_root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "ledger.db"
            inventory = project_root / "examples" / "inventory.csv"
            recalls = project_root / "examples" / "cpsc-recalls.sample.json"

            self.assertEqual(self.run_cli("init", "--db", str(database))[0], 0)
            self.assertEqual(self.run_cli("import", str(inventory), "--db", str(database))[0], 0)
            self.assertEqual(
                self.run_cli("sync", "--file", str(recalls), "--db", str(database))[0],
                0,
            )
            exit_code, output, _ = self.run_cli("check", "--json", "--db", str(database))

            self.assertEqual(exit_code, 0)
            matches = json.loads(output)
            self.assertEqual({match["match_type"] for match in matches}, {"exact", "candidate"})

    def test_offline_workflow_finds_and_reviews_owned_products(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database = root / "ledger.db"
            inventory = root / "inventory.csv"
            recalls = root / "recalls.json"
            inventory.write_text(
                "item_id,brand,name,upc\n"
                "fan-exact,Hampton Bay,Halwin Ceiling Fan,840059614922\n"
                "fan-candidate,Hampton Bay,Halwin Ceiling Fan,\n",
                encoding="utf-8",
            )
            recalls.write_text(
                json.dumps(
                    [
                        {
                            "RecallID": 10930,
                            "RecallNumber": "26702",
                            "RecallDate": "2026-08-13T00:00:00",
                            "LastPublishDate": "2026-08-20T00:00:00",
                            "Title": "Hampton Bay Halwin \u001b[31mCeiling Fans Recalled",
                            "Description": "The fan blades can detach.",
                            "URL": "https://www.cpsc.gov/Recalls/2026/example",
                            "Products": [
                                {
                                    "Name": "Halwin 52-Inch Ceiling Fans",
                                    "Description": "",
                                    "Model": "",
                                }
                            ],
                            "ProductUPCs": [{"UPC": "840059614922"}],
                            "Manufacturers": [{"Name": "Youngo Limited"}],
                            "Hazards": [{"Name": "Impact hazard"}],
                            "Remedies": [{"Name": "Stop use"}],
                        }
                    ]
                ),
                encoding="utf-8",
            )

            self.assertEqual(self.run_cli("init", "--db", str(database))[0], 0)
            self.assertEqual(self.run_cli("import", str(inventory), "--db", str(database))[0], 0)
            self.assertEqual(
                self.run_cli("sync", "--file", str(recalls), "--db", str(database))[0],
                0,
            )
            exit_code, output, _ = self.run_cli("check", "--json", "--db", str(database))
            matches = json.loads(output)
            self.assertEqual(exit_code, 0)
            self.assertEqual({match["match_type"] for match in matches}, {"exact", "candidate"})
            _, human_output, _ = self.run_cli("check", "--db", str(database))
            self.assertNotIn("\u001b", human_output)

            candidate = next(match for match in matches if match["match_type"] == "candidate")
            self.assertEqual(
                self.run_cli(
                    "review",
                    str(candidate["match_id"]),
                    "--status",
                    "ignored",
                    "--db",
                    str(database),
                )[0],
                0,
            )
            _, output, _ = self.run_cli("check", "--json", "--db", str(database))
            reviewed = json.loads(output)
            candidate = next(match for match in reviewed if match["match_type"] == "candidate")
            self.assertEqual(candidate["review_status"], "ignored")

    def test_first_network_sync_requires_an_explicit_start_date(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "ledger.db"
            self.run_cli("init", "--db", str(database))

            exit_code, _, error = self.run_cli("sync", "--db", str(database))

            self.assertEqual(exit_code, 1)
            self.assertIn("--since", error)

    @staticmethod
    def run_cli(*arguments: str) -> tuple[int, str, str]:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            exit_code = main(list(arguments))
        return exit_code, stdout.getvalue(), stderr.getvalue()


if __name__ == "__main__":
    unittest.main()
