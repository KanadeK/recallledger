import io
import json
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from recallledger.cpsc import build_recall_url, fetch_recall_records, parse_recall_records
from recallledger.errors import RecallLedgerError


class CpscBoundaryTests(unittest.TestCase):
    def test_official_json_shape_is_normalized_for_storage(self):
        payload = [
            {
                "RecallID": 10930,
                "RecallNumber": "26702",
                "RecallDate": "2026-08-13T00:00:00",
                "LastPublishDate": "2026-08-20T00:00:00",
                "Title": "Hampton Bay Halwin 52-Inch Ceiling Fans Recalled",
                "Description": "The fan blades can detach during use.",
                "URL": "https://www.cpsc.gov/Recalls/2026/example",
                "Products": [
                    {
                        "Name": "Halwin 52-Inch Ceiling Fans",
                        "Description": "Ceiling fan",
                        "Model": "",
                    }
                ],
                "ProductUPCs": [{"UPC": "840059614922"}],
                "Manufacturers": [{"Name": "Youngo Limited"}],
                "Hazards": [{"Name": "Impact and injury hazards"}],
                "Remedies": [{"Name": "Stop use and contact the retailer"}],
            }
        ]

        records = parse_recall_records(payload)

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["recall_id"], 10930)
        self.assertEqual(records[0]["upcs"], ["840059614922"])
        self.assertEqual(records[0]["products"][0]["name"], "Halwin 52-Inch Ceiling Fans")
        self.assertEqual(records[0]["manufacturers"], ["Youngo Limited"])
        self.assertEqual(records[0]["raw"], payload[0])

    def test_non_array_or_missing_identity_fails_fast(self):
        with self.assertRaisesRegex(RecallLedgerError, "JSON array"):
            parse_recall_records({"RecallID": 10930})
        with self.assertRaisesRegex(RecallLedgerError, "RecallID"):
            parse_recall_records([{"RecallNumber": "26702"}])

    def test_url_uses_documented_last_publish_date_filter(self):
        url = build_recall_url("2026-08-01")

        parsed = urlparse(url)
        query = parse_qs(parsed.query)
        self.assertEqual(parsed.scheme, "https")
        self.assertEqual(query["format"], ["json"])
        self.assertEqual(query["LastPublishDateStart"], ["2026-08-01"])

    def test_invalid_since_date_is_rejected_before_network_access(self):
        with self.assertRaisesRegex(RecallLedgerError, "YYYY-MM-DD"):
            build_recall_url("08/01/2026")

    def test_malformed_publish_date_is_rejected_before_storage(self):
        payload = [
            {
                "RecallID": 10930,
                "RecallNumber": "26702",
                "RecallDate": "2026-08-13T00:00:00",
                "LastPublishDate": "not-a-date",
                "Title": "Ceiling fans recalled",
                "URL": "https://www.cpsc.gov/Recalls/2026/example",
            }
        ]

        with self.assertRaisesRegex(RecallLedgerError, "LastPublishDate"):
            parse_recall_records(payload)

    def test_fetch_parses_the_http_json_response(self):
        payload = [
            {
                "RecallID": 10930,
                "RecallNumber": "26702",
                "RecallDate": "2026-08-13T00:00:00",
                "LastPublishDate": "2026-08-20T00:00:00",
                "Title": "Ceiling fans recalled",
                "Description": "",
                "URL": "https://www.cpsc.gov/Recalls/2026/example",
                "Products": [],
                "ProductUPCs": [],
                "Manufacturers": [],
                "Hazards": [],
                "Remedies": [],
            }
        ]
        response = io.BytesIO(json.dumps(payload).encode("utf-8"))

        with patch("recallledger.cpsc.urlopen", return_value=response):
            records = fetch_recall_records("2026-08-01")

        self.assertEqual(records[0]["recall_id"], 10930)


if __name__ == "__main__":
    unittest.main()
