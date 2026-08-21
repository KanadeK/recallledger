import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from recallledger.db import (
    connect_database,
    import_inventory_csv,
    initialize_database,
    list_active_matches,
    recompute_matches,
    review_match,
    upsert_recalls,
)


RECALL = {
    "recall_id": 10930,
    "recall_number": "26702",
    "recall_date": "2026-08-13T00:00:00",
    "last_publish_date": "2026-08-20T00:00:00",
    "title": "Hampton Bay Halwin 52-Inch Ceiling Fans Recalled",
    "description": "The fan blades can detach during use.",
    "url": "https://www.cpsc.gov/Recalls/2026/example",
    "products": [
        {"name": "Halwin 52-Inch Ceiling Fans", "description": "", "model": ""}
    ],
    "upcs": ["840059614922"],
    "manufacturers": ["Youngo Limited"],
    "hazards": ["Impact and injury hazards"],
    "remedies": ["Stop use and contact the retailer"],
    "raw": {"RecallID": 10930},
}


class MatchPersistenceTests(unittest.TestCase):
    def test_matches_and_review_state_survive_recomputation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inventory = root / "inventory.csv"
            inventory.write_text(
                "item_id,brand,name,upc\n"
                "fan-exact,Hampton Bay,Halwin Ceiling Fan,840059614922\n"
                "fan-candidate,Hampton Bay,Halwin Ceiling Fan,\n",
                encoding="utf-8",
            )
            with closing(connect_database(root / "ledger.db", create=True)) as connection:
                initialize_database(connection)
                import_inventory_csv(connection, inventory)
                upsert_recalls(connection, [RECALL])

                self.assertEqual(recompute_matches(connection), 2)
                matches = {row["item_id"]: row for row in list_active_matches(connection)}
                self.assertEqual(matches["fan-exact"]["match_type"], "exact")
                self.assertEqual(matches["fan-candidate"]["match_type"], "candidate")

                review_match(connection, matches["fan-candidate"]["match_id"], "ignored")
                recompute_matches(connection)
                matches = {row["item_id"]: row for row in list_active_matches(connection)}
                self.assertEqual(matches["fan-candidate"]["review_status"], "ignored")

                inventory.write_text(
                    "item_id,brand,name\nfan-candidate,Other Brand,Unrelated Toaster\n",
                    encoding="utf-8",
                )
                import_inventory_csv(connection, inventory)
                recompute_matches(connection)
                active_ids = {row["item_id"] for row in list_active_matches(connection)}
                self.assertEqual(active_ids, {"fan-exact"})

if __name__ == "__main__":
    unittest.main()
