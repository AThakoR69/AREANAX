import os
import unittest
import openpyxl
from utils.points import calculate_match_points, calculate_rank_points, calculate_kill_points
from utils.excel_export import generate_match_score_template, SCORE_TEMPLATE_HEADERS
from utils.excel_import import parse_score_rows, normalize_header, _column_map
from config import Config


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

    def test_game_maps_config(self):
        self.assertIn("BGMI", Config.GAME_MAPS)
        self.assertIn("Free Fire", Config.GAME_MAPS)
        self.assertIn("Call of Duty: Mobile", Config.GAME_MAPS)

        bgmi_maps = Config.GAME_MAPS["BGMI"]
        self.assertIn("Erangel", bgmi_maps)
        self.assertIn("Miramar", bgmi_maps)

        ff_maps = Config.GAME_MAPS["Free Fire"]
        self.assertIn("Bermuda", ff_maps)
        self.assertIn("Purgatory", ff_maps)


class TestExcelScoreImporterUpdate3(unittest.TestCase):

    def setUp(self):
        self.test_files = []

    def tearDown(self):
        for path in self.test_files:
            if os.path.exists(path):
                try:
                    os.remove(path)
                except Exception:
                    pass

    def test_blank_template_structure(self):
        """Verify generated template has Match Scores and Instructions sheets with 15 columns (Update 7+)."""
        path = os.path.join(Config.EXCEL_EXPORT_DIR, "test_template_run.xlsx")
        self.test_files.append(path)
        generated_path = generate_match_score_template(path)
        self.assertTrue(os.path.exists(generated_path))

        wb = openpyxl.load_workbook(generated_path)
        self.assertIn("Match Scores", wb.sheetnames)
        self.assertIn("Instructions", wb.sheetnames)

        ws = wb["Match Scores"]
        headers = [cell.value for cell in ws[1]]
        self.assertEqual(headers, SCORE_TEMPLATE_HEADERS)
        self.assertEqual(len(headers), 15)
        self.assertIn("Player 1 Kills", headers)
        self.assertIn("Player 1 Damage", headers)
        self.assertIn("Player 4 Kills", headers)
        self.assertIn("Player 4 Damage", headers)

        # Under Update 7+, ranks and score fields are left blank for manual admin entry
        self.assertIsNone(ws["A2"].value)
        self.assertIsNone(ws["C2"].value)
        self.assertIsNone(ws["E2"].value)

    def test_book4_backward_compatibility(self):
        """Verify backward compatibility with Book4.xlsx raw headers and typo 'p1 danage'."""
        path = "test_book4_compat.xlsx"
        self.test_files.append(path)

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Sheet1"
        ws.append([
            "rank ", "team name", "Team kills",
            "p1 kills", "p1 danage", "p2 kills", "p2 damage",
            "p3 kills", "p3 damage", "p4 kills", "p4 damage"
        ])
        ws.append(["#1", "Team Desi", 5, 1, 500, 2, 800, 1, 250, 1, 150])
        wb.save(path)
        wb.close()

        res = parse_score_rows(path)
        self.assertEqual(len(res["errors"]), 0)
        self.assertEqual(len(res["rows"]), 1)
        row = res["rows"][0]
        self.assertEqual(row["team_name"], "Team Desi")
        self.assertEqual(row["rank"], 1)
        self.assertEqual(row["team_kills"], 5)
        # Player 1 damage from 'p1 danage'
        self.assertEqual(row["players"][0]["damage"], 500)
        self.assertEqual(row["players"][0]["kills"], 1)
        self.assertEqual(row["players"][1]["damage"], 800)

    def test_player_kill_sum_consistency_warning(self):
        """Verify warning generated when sum of 4 player kills does not equal team kills."""
        path = "test_kill_discrepancy.xlsx"
        self.test_files.append(path)

        wb = openpyxl.Workbook()
        ws = wb.active
        legacy_headers = [
            "Rank", "Team Name", "Team Kills",
            "Player 1 Kills", "Player 1 Damage",
            "Player 2 Kills", "Player 2 Damage",
            "Player 3 Kills", "Player 3 Damage",
            "Player 4 Kills", "Player 4 Damage"
        ]
        ws.append(legacy_headers)
        # Team kills = 10, but sum(1+1+1+1) = 4
        ws.append(["1", "Alpha Squad", 10, 1, 200, 1, 200, 1, 200, 1, 200])
        wb.save(path)
        wb.close()

        res = parse_score_rows(path)
        self.assertEqual(len(res["errors"]), 0)
        self.assertTrue(any("do not equal the sum of player kills" in w for w in res["warnings"]))

    def test_negative_values_rejected(self):
        """Verify negative values in kills or damage are flagged as row errors."""
        path = "test_negative_vals.xlsx"
        self.test_files.append(path)

        wb = openpyxl.Workbook()
        ws = wb.active
        legacy_headers = [
            "Rank", "Team Name", "Team Kills",
            "Player 1 Kills", "Player 1 Damage",
            "Player 2 Kills", "Player 2 Damage",
            "Player 3 Kills", "Player 3 Damage",
            "Player 4 Kills", "Player 4 Damage"
        ]
        ws.append(legacy_headers)
        ws.append(["1", "Beta Squad", -2, 1, 100, 0, -50, 0, 0, 0, 0])
        wb.save(path)
        wb.close()

        res = parse_score_rows(path)
        self.assertTrue(any("cannot be negative" in err for err in res["errors"]))


if __name__ == "__main__":
    unittest.main()
