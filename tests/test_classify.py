import unittest
from xhscrawler.classify import validate_selection,payload

class ClassificationTests(unittest.TestCase):
    def test_reviewed_titles(self):
        rows=[{"keyword":"A"},{"keyword":"B"}]
        self.assertEqual(payload({"candidates":rows}),[{"id":1,"title":"A"},{"id":2,"title":"B"}])
        self.assertEqual(validate_selection({"groups":[{"keyword":"AB","ids":[1,2]}]},rows)[0]["titles"],["A","B"])
    def test_invalid_ids(self):
        for ids in ([2],[True],[1,1]):
            with self.assertRaises(ValueError):
                validate_selection({"groups":[{"keyword":"A","ids":ids}]},[{"keyword":"A"}])
