import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from recallledger.db import (
    connect_database,
    initialize_database,
    latest_publish_date,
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
    "products": [{"name": "Halwin 52-Inch Ceiling Fans", "model": ""}],
    "upcs": ["840059614922"],
    "manufacturers": ["Youngo Limited"],
    "hazards": ["Impact and injury hazards"],
    "remedies": ["Stop use and contact the retailer"],
    "raw": {"RecallID": 10930},
}


class RecallPersistenceTests(unittest.TestCase):
    def test_upsert_tracks_latest_publish_date(self):
        with tempfile.TemporaryDirectory() as directory:
            with closing(
                connect_database(Path(directory) / "ledger.db", create=True)
            ) as connection:
                initialize_database(connection)
                self.assertIsNone(latest_publish_date(connection))

                self.assertEqual(upsert_recalls(connection, [RECALL]), 1)

                self.assertEqual(latest_publish_date(connection), "2026-08-20")
                stored = connection.execute(
                    "SELECT recall_number, title FROM recalls"
                ).fetchone()
                self.assertEqual(stored["recall_number"], "26702")
                self.assertIn("Hampton Bay", stored["title"])


if __name__ == "__main__":
    unittest.main()
