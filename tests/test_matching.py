import unittest

from recallledger.matching import match_item


class MatchItemTests(unittest.TestCase):
    def test_exact_upc_is_strong_evidence_despite_formatting(self):
        item = {
            "brand": "Unrelated store label",
            "name": "Ceiling fan",
            "model": "",
            "upc": "8 40059-614922",
        }
        recall = {
            "title": "Hampton Bay ceiling fans recalled",
            "products": [{"name": "Halwin fan", "model": ""}],
            "upcs": ["840059614922"],
            "manufacturers": ["Youngo Limited"],
        }

        evidence = match_item(item, recall)

        self.assertEqual(evidence.match_type, "exact")
        self.assertEqual(evidence.score, 1.0)
        self.assertIn("UPC", evidence.reason)

    def test_model_token_and_brand_alignment_are_exact_evidence(self):
        item = {
            "brand": "Northwind",
            "name": "Portable heater",
            "model": "NW-200",
            "upc": "",
        }
        recall = {
            "title": "Northwind portable heaters recalled",
            "products": [
                {"name": "Portable heater", "model": "NW-100, NW-200 and NW-300"}
            ],
            "upcs": [],
            "manufacturers": ["Northwind Appliances"],
        }

        evidence = match_item(item, recall)

        self.assertEqual(evidence.match_type, "exact")
        self.assertEqual(evidence.score, 0.98)
        self.assertIn("model", evidence.reason.lower())

    def test_model_without_brand_alignment_stays_a_candidate(self):
        item = {
            "brand": "Different Brand",
            "name": "Portable heater",
            "model": "NW-200",
            "upc": "",
        }
        recall = {
            "title": "Northwind portable heaters recalled",
            "products": [{"name": "Portable heater", "model": "NW-200"}],
            "upcs": [],
            "manufacturers": ["Northwind Appliances"],
        }

        evidence = match_item(item, recall)

        self.assertEqual(evidence.match_type, "candidate")
        self.assertEqual(evidence.score, 0.85)

    def test_similar_name_with_aligned_brand_is_only_a_candidate(self):
        item = {
            "brand": "Hampton Bay",
            "name": "Halwin Ceiling Fan",
            "model": "",
            "upc": "",
        }
        recall = {
            "title": "Hampton Bay Halwin ceiling fans recalled",
            "products": [{"name": "Halwin 52-Inch Ceiling Fans", "model": ""}],
            "upcs": [],
            "manufacturers": ["Youngo Limited"],
        }

        evidence = match_item(item, recall)

        self.assertEqual(evidence.match_type, "candidate")
        self.assertGreaterEqual(evidence.score, 0.72)

    def test_similar_name_without_brand_alignment_does_not_match(self):
        item = {
            "brand": "Another Brand",
            "name": "Halwin Ceiling Fan",
            "model": "",
            "upc": "",
        }
        recall = {
            "title": "Hampton Bay Halwin ceiling fans recalled",
            "products": [{"name": "Halwin 52-Inch Ceiling Fans", "model": ""}],
            "upcs": [],
            "manufacturers": ["Youngo Limited"],
        }

        self.assertIsNone(match_item(item, recall))


if __name__ == "__main__":
    unittest.main()
