import unittest
from utils.ocr_engine import parse_ocr_lines


class TestOcrEngine(unittest.TestCase):

    def test_ocr_line_parsing(self):
        sample_lines = [
            {"text": "1 GodLike 14", "prob": 0.95, "box": []},
            {"text": "2 Soul Warriors 8", "prob": 0.90, "box": []}
        ]
        parsed = parse_ocr_lines(sample_lines)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0]["rank"], 1)
        self.assertEqual(parsed[0]["team_name"], "GodLike")
        self.assertEqual(parsed[0]["kills"], 14)


if __name__ == "__main__":
    unittest.main()
