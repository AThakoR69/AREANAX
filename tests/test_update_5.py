"""
ArenaX Update 5.0 Comprehensive Regression & Integration Tests
Tests:
1. OCR engine and parsing routines
2. Admin tournament creation permission matrix
3. News publish, edit, like/unlike toggle and likes_count persistence
4. Registered team removal without destroying user accounts
"""
import unittest
from app import create_app
from models import Admin, News, Team, Tournament, Match, User
from utils.ocr_engine import parse_ocr_lines, export_ocr_preview_to_excel
from utils.db import query_db, execute_db


class TestUpdate5Features(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = create_app("default")
        cls.app.config["TESTING"] = True
        cls.app.config["WTF_CSRF_ENABLED"] = False
        cls.client = cls.app.test_client()

    # --------------------------------------------------------------------------
    # 1. OCR ENGINE TESTS
    # --------------------------------------------------------------------------
    def test_ocr_line_parsing_variants(self):
        sample_lines = [
            {"text": "#1 GodLike Cyber 16", "prob": 0.95},
            {"text": "2 Soul Warriors 10", "prob": 0.91},
            {"text": "Rank 3 Global Esports 8", "prob": 0.88},
            {"text": "No. 4 Team Tamilas 5", "prob": 0.85},
            {"text": "5 Reckoning Esports Kills: 7", "prob": 0.89},
        ]
        parsed = parse_ocr_lines(sample_lines)
        self.assertGreaterEqual(len(parsed), 4)
        self.assertEqual(parsed[0]["rank"], 1)
        self.assertIn("GodLike", parsed[0]["team_name"])
        self.assertEqual(parsed[0]["kills"], 16)

    def test_ocr_preview_to_excel_export(self):
        sample_data = {
            "teams": [
                {"rank": 1, "team_name": "TestTeamAlpha", "kills": 12, "damage": 2400, "player1_kills": 4, "player2_kills": 3, "player3_kills": 3, "player4_kills": 2},
                {"rank": 2, "team_name": "TestTeamBeta", "kills": 6, "damage": 1200}
            ]
        }
        excel_path = export_ocr_preview_to_excel(sample_data, "test_ocr_export.xlsx")
        import os
        self.assertTrue(os.path.exists(excel_path))
        import pandas as pd
        df = pd.read_excel(excel_path)
        self.assertEqual(len(df), 2)
        self.assertEqual(df.iloc[0]["Team Name"], "TestTeamAlpha")
        self.assertEqual(int(df.iloc[0]["Team Kills"]), 12)

    # --------------------------------------------------------------------------
    # 2. ADMIN TOURNAMENT PERMISSIONS
    # --------------------------------------------------------------------------
    def test_admin_tournament_permissions(self):
        # 1. Superadmin role check
        self.assertTrue(Admin.can_create_tournaments(1, "superadmin"))

        # 2. Create test admin without tournament permission
        test_email = "test_perm_admin@arenax.com"
        execute_db("DELETE FROM admins WHERE email = %s", (test_email,))
        admin_id = Admin.create("perm_test_admin", test_email, "SecurePassword123#", role="admin", can_create_tournaments=0)

        # Should be false initially
        self.assertFalse(Admin.can_create_tournaments(admin_id, "admin"))

        # 3. Super admin grants tournament creation permission
        Admin.update_permissions(admin_id, can_create_tournaments=1)
        self.assertTrue(Admin.can_create_tournaments(admin_id, "admin"))

        # 4. Revoke permission
        Admin.update_permissions(admin_id, can_create_tournaments=0)
        self.assertFalse(Admin.can_create_tournaments(admin_id, "admin"))

        # Cleanup
        execute_db("DELETE FROM admins WHERE id = %s", (admin_id,))

    # --------------------------------------------------------------------------
    # 3. NEWS PUBLISH & LIKES WORKFLOW
    # --------------------------------------------------------------------------
    def test_news_publish_and_likes(self):
        # 1. Create a news article
        title = "Championship Grand Finals Update 5.0"
        news_id = News.create(
            title=title,
            summary="Exciting new finals announced",
            content="Full match details and schedules for all divisions.",
            category="Championship",
            is_published=1
        )
        self.assertIsNotNone(news_id)

        # Verify article exists
        article = News.get_by_id(news_id)
        self.assertIsNotNone(article)
        self.assertEqual(article["title"], title)
        self.assertEqual(article["likes_count"], 0)

        # 2. Get or create a test user
        test_user = query_db("SELECT id FROM users LIMIT 1", one=True)
        if not test_user:
            user_id, _ = execute_db(
                "INSERT INTO users (name, email, password_hash, role) VALUES ('TestUser', 'news_test@arenax.com', 'hash', 'user')"
            )
        else:
            user_id = test_user["id"]

        # 3. User likes the article
        res1 = News.toggle_like(news_id, user_id)
        self.assertTrue(res1["liked"])
        self.assertEqual(res1["likes_count"], 1)

        # Verify persistence
        self.assertTrue(News.has_user_liked(news_id, user_id))
        art_check = News.get_by_id(news_id)
        self.assertEqual(art_check["likes_count"], 1)

        # 4. User unlikes the article
        res2 = News.toggle_like(news_id, user_id)
        self.assertFalse(res2["liked"])
        self.assertEqual(res2["likes_count"], 0)
        self.assertFalse(News.has_user_liked(news_id, user_id))

        # Cleanup
        News.delete(news_id)

    # --------------------------------------------------------------------------
    # 4. REGISTERED TEAM REMOVAL (PRESERVES USER ACCOUNTS)
    # --------------------------------------------------------------------------
    def test_remove_registered_team(self):
        # 1. Ensure a tournament exists
        tourney = query_db("SELECT id FROM tournaments LIMIT 1", one=True)
        if not tourney:
            tourney_id = Tournament.create(
                title="Test Tournament Removal",
                game="BGMI",
                description="Test desc",
                match_date="2026-12-01",
                match_time="18:00:00",
                slots=20
            )
        else:
            tourney_id = tourney["id"]

        # 2. Ensure a test user exists
        u = query_db("SELECT id FROM users WHERE email = 'captain_test@arenax.com'", one=True)
        if not u:
            user_id, _ = execute_db(
                "INSERT INTO users (name, email, password_hash, in_game_uid, role) VALUES ('Captain Test', 'captain_test@arenax.com', 'hash', '512345678', 'user')"
            )
        else:
            user_id = u["id"]

        # Clean any old test team
        execute_db("DELETE FROM teams WHERE team_name = 'SquadToDelete' AND tournament_id = %s", (tourney_id,))

        # Register team
        team_id = Team.create(
            tournament_id=tourney_id,
            user_id=user_id,
            team_name="SquadToDelete",
            leader_name="Captain Test",
            leader_email="captain_test@arenax.com",
            leader_uid="512345678",
            leader_phone="9876543210"
        )
        self.assertIsNotNone(team_id)

        # Add players
        Team.add_players(team_id, [
            {"name": "Player 1", "uid": "512345678", "role": "IGL"},
            {"name": "Player 2", "uid": "512345679", "role": "Rusher"}
        ])

        # Verify players exist
        players_before = Team.get_players(team_id)
        self.assertEqual(len(players_before), 2)

        # Remove team registration
        Team.delete_tournament_registration(team_id, tourney_id)

        # Verify team is deleted from tournament
        team_check = Team.get_by_id(team_id)
        self.assertIsNone(team_check)

        # Verify team players deleted
        players_after = Team.get_players(team_id)
        self.assertEqual(len(players_after), 0)

        # CRITICAL CHECK: Verify user account STILL exists intact!
        user_still_exists = query_db("SELECT id, name FROM users WHERE id = %s", (user_id,), one=True)
        self.assertIsNotNone(user_still_exists)
        self.assertEqual(user_still_exists["name"], "Captain Test")

    # --------------------------------------------------------------------------
    # 5. EXCEL & OCR ROUTE SESSION / IMPORT INTEGRITY
    # --------------------------------------------------------------------------
    def test_excel_upload_scores_route_renders(self):
        """Ensure /admin/excel/upload-scores loads without NameError or 500."""
        with self.client.session_transaction() as sess:
            sess["admin_logged_in"] = True
            sess["admin_id"] = 1
            sess["admin_role"] = "superadmin"
            sess["admin_name"] = "Super Admin"

        resp = self.client.get("/admin/excel/upload-scores")
        self.assertEqual(resp.status_code, 200)

    def test_ocr_upload_route_renders(self):
        """Ensure /admin/ocr/upload loads without NameError or 500."""
        with self.client.session_transaction() as sess:
            sess["admin_logged_in"] = True
            sess["admin_id"] = 1
            sess["admin_role"] = "superadmin"
            sess["admin_name"] = "Super Admin"

        resp = self.client.get("/admin/ocr/upload")
        self.assertEqual(resp.status_code, 200)



if __name__ == "__main__":
    unittest.main()
