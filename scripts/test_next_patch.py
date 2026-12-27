import unittest

from next_patch import choose_patch


class PatchTests(unittest.TestCase):
    tags = [("v0.1.9", "a"), ("v0.1.10", "b"), ("v0.1.11-rc", "c"),
            ("test-v0.1.99", "d"), ("v0.2.8", "e"), ("v0.1.014", "f")]

    def test_numeric_order_and_line(self):
        self.assertEqual(choose_patch("0.1.1", "new", self.tags), "v0.1.11")

    def test_retry_reuses_revision(self):
        self.assertEqual(choose_patch("0.1.1", "a", self.tags), "v0.1.9")

    def test_new_line(self):
        self.assertEqual(choose_patch("0.3.0", "new", self.tags), "v0.3.0")


if __name__ == "__main__":
    unittest.main()
