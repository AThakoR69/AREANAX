import unittest
from utils.points import calculate_match_points, calculate_rank_points, calculate_kill_points


class TestExcelPoints(unittest.TestCase):

    def test_point_calculations(self):
        # Rank 1 = 15 pts + 10 kills = 25 pts
        res1 = calculate_match_points(1, 10)
        self.assertEqual(res1["rank_points"], 15)
        self.assertEqual(res1["kill_points"], 10)
        self.assertEqual(res1["total_points"], 25)

        # Rank 2 = 12 pts + 5 kills = 17 pts
        res2 = calculate_match_points(2, 5)
        self.assertEqual(res2["rank_points"], 12)
        self.assertEqual(res2["kill_points"], 5)
        self.assertEqual(res2["total_points"], 17)

        # Rank 9+ = 0 rank pts
        res9 = calculate_match_points(9, 3)
        self.assertEqual(res9["rank_points"], 0)
        self.assertEqual(res9["total_points"], 3)


if __name__ == "__main__":
    unittest.main()
