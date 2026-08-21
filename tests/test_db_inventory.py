import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from recallledger.db import connect_database, import_inventory_csv, initialize_database
from recallledger.errors import RecallLedgerError


class InventoryPersistenceTests(unittest.TestCase):
    def test_import_upserts_items_by_stable_item_id(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database_path = root / "ledger.db"
            csv_path = root / "inventory.csv"
            csv_path.write_text(
                "item_id,brand,name,model,upc,serial,purchase_date,notes\n"
                "fan-bedroom,Hampton Bay,Halwin Ceiling Fan,,840059614922,"
                ",2024-05-01,Bedroom\n",
                encoding="utf-8",
            )
            with closing(connect_database(database_path, create=True)) as connection:
                initialize_database(connection)

                imported = import_inventory_csv(connection, csv_path)

                self.assertEqual(imported, 1)
                row = connection.execute(
                    "SELECT item_id, name, upc FROM inventory_items"
                ).fetchone()
                self.assertEqual(
                    dict(row),
                    {
                        "item_id": "fan-bedroom",
                        "name": "Halwin Ceiling Fan",
                        "upc": "840059614922",
                    },
                )

                csv_path.write_text(
                    "item_id,brand,name\nfan-bedroom,Hampton Bay,Halwin 52-Inch Ceiling Fan\n",
                    encoding="utf-8",
                )
                import_inventory_csv(connection, csv_path)
                rows = connection.execute(
                    "SELECT item_id, name, upc FROM inventory_items"
                ).fetchall()
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["name"], "Halwin 52-Inch Ceiling Fan")
                self.assertEqual(rows[0]["upc"], "")

    def test_import_rejects_missing_required_columns(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            csv_path = root / "inventory.csv"
            csv_path.write_text("brand,name\nHampton Bay,Fan\n", encoding="utf-8")
            with closing(connect_database(root / "ledger.db", create=True)) as connection:
                initialize_database(connection)

                with self.assertRaisesRegex(RecallLedgerError, "missing required columns"):
                    import_inventory_csv(connection, csv_path)

    def test_import_requires_canonical_purchase_date(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            csv_path = root / "inventory.csv"
            csv_path.write_text(
                "item_id,brand,name,purchase_date\nfan,Hampton Bay,Fan,20240501\n",
                encoding="utf-8",
            )
            with closing(connect_database(root / "ledger.db", create=True)) as connection:
                initialize_database(connection)

                with self.assertRaisesRegex(RecallLedgerError, "YYYY-MM-DD"):
                    import_inventory_csv(connection, csv_path)


if __name__ == "__main__":
    unittest.main()
