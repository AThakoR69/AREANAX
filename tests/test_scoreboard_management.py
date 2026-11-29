"""
ArenaX Scoreboard Removal / Deletion Management Tests
Tests:
1. Unauthorized deletion attempts (guest or non-admin)
2. Restricted Admin trying to delete from unassigned tournament (Permission enforcement)
3. Authorized Admin deleting scoreboard from assigned tournament
4. Super Admin deleting scoreboard from any tournament
5. Leaderboard recalculation after scoreboard removal across multi-match tournaments
6. Database integrity: Teams, Users, Players, Matches, and Tournaments are preserved
7. Clear entire tournament standings / scoreboards
8. Confirmation modal markup in UI
"""
import unittest
from app import create_app
from models import Admin, AdminAssignment, Tournament, Match, Team, User, Scoreboard, Leaderboard
from utils.db import query_db, execute_db
from utils.points import calculate_match_points, recalculate_tournament_leaderboard


class TestScoreboardManagement(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = create_app("default")
        cls.app.config["TESTING"] = True
        cls.app.config["WTF_CSRF_ENABLED"] = False
        cls.client = cls.app.test_client()

    def setUp(self):
        # Create unique test tournament
        self.tourney_id, _ = execute_db(
            """
            INSERT INTO tournaments 
            (title, game, status, max_teams, roster_size, match_format, prize_pool, match_date, results_finalized)
            VALUES ('Scoreboard Test Tourney A', 'BGMI', 'Ongoing', 16, 4, 2, 5000, CURDATE(), 0)
            """
        )
        self.tourney_b_id, _ = execute_db(
            """
            INSERT INTO tournaments 
            (title, game, status, max_teams, roster_size, match_format, prize_pool, match_date, results_finalized)
            VALUES ('Scoreboard Test Tourney B (Unassigned)', 'BGMI', 'Ongoing', 16, 4, 1, 3000, CURDATE(), 0)
            """
        )

        # Create matches
        self.match_1_id, _ = execute_db(
            """
            INSERT INTO matches (tournament_id, match_number, map_name, status)
            VALUES (%s, 1, 'Erangel', 'Completed')
            """,
            (self.tourney_id,)
        )
        self.match_2_id, _ = execute_db(
            """
            INSERT INTO matches (tournament_id, match_number, map_name, status)
            VALUES (%s, 2, 'Miramar', 'Completed')
            """,
            (self.tourney_id,)
        )
        self.match_b_id, _ = execute_db(
            """
            INSERT INTO matches (tournament_id, match_number, map_name, status)
            VALUES (%s, 1, 'Erangel', 'Completed')
            """,
            (self.tourney_b_id,)
        )

        # Ensure test user
        u = query_db("SELECT id FROM users WHERE email = 'score_captain@arenax.com'", one=True)
        if not u:
            self.user_id, _ = execute_db(
                "INSERT INTO users (name, email, password_hash, in_game_uid, role) VALUES ('Score Captain', 'score_captain@arenax.com', 'hash', '9988776655', 'user')"
            )
        else:
            self.user_id = u["id"]

        # Register test team
        self.team_id = Team.create(
            tournament_id=self.tourney_id,
            user_id=self.user_id,
            team_name="Cyber Dragons",
            leader_name="Score Captain",
            leader_email="score_captain@arenax.com",
            leader_uid="9988776655",
            leader_phone="9876543210"
        )
        Team.add_players(self.team_id, [
            {"name": "Dragon One", "uid": "9988776655", "role": "IGL"},
            {"name": "Dragon Two", "uid": "9988776656", "role": "Assaulter"}
        ])

        # Team for tourney B
        self.team_b_id = Team.create(
            tournament_id=self.tourney_b_id,
            user_id=self.user_id,
            team_name="Phantom Squad",
            leader_name="Score Captain",
            leader_email="score_captain@arenax.com",
            leader_uid="9988776655",
            leader_phone="9876543210"
        )

        # Populate scores for Match 1: Rank 1 (15 pts) + 5 kills = 20 pts
        execute_db(
            """
            INSERT INTO match_scores (match_id, tournament_id, team_id, `rank`, rank_points, kills, kill_points, total_points)
            VALUES (%s, %s, %s, 1, 15, 5, 5, 20)
            """,
            (self.match_1_id, self.tourney_id, self.team_id)
        )
        execute_db(
            """
            INSERT INTO player_match_scores (match_id, tournament_id, team_id, player_name, kills, damage)
            VALUES (%s, %s, %s, 'Dragon One', 3, 450)
            """,
            (self.match_1_id, self.tourney_id, self.team_id)
        )

        # Populate scores for Match 2: Rank 2 (12 pts) + 3 kills = 15 pts
        execute_db(
            """
            INSERT INTO match_scores (match_id, tournament_id, team_id, `rank`, rank_points, kills, kill_points, total_points)
            VALUES (%s, %s, %s, 2, 12, 3, 3, 15)
            """,
            (self.match_2_id, self.tourney_id, self.team_id)
        )

        # Populate scores for Match B
        execute_db(
            """
            INSERT INTO match_scores (match_id, tournament_id, team_id, `rank`, rank_points, kills, kill_points, total_points)
            VALUES (%s, %s, %s, 1, 15, 2, 2, 17)
            """,
            (self.match_b_id, self.tourney_b_id, self.team_b_id)
        )

        # Calculate initial leaderboards
        recalculate_tournament_leaderboard(self.tourney_id)
        recalculate_tournament_leaderboard(self.tourney_b_id)

        # Create or fetch restricted admin
        adm = query_db("SELECT id FROM admins WHERE email = 'restricted_mgr@arenax.com'", one=True)
        if not adm:
            self.admin_id = Admin.create(
                username="restricted_mgr",
                email="restricted_mgr@arenax.com",
                password="password123",
                role="admin"
            )
        else:
            self.admin_id = adm["id"]

        # Assign admin to Tourney A only
        AdminAssignment.assign_tournaments(self.admin_id, [self.tourney_id])

    def tearDown(self):
        # Cleanup test records
        for tid in (getattr(self, "tourney_id", None), getattr(self, "tourney_b_id", None)):
            if tid:
                execute_db("DELETE FROM player_match_scores WHERE tournament_id = %s", (tid,))
                execute_db("DELETE FROM match_scores WHERE tournament_id = %s", (tid,))
                execute_db("DELETE FROM leaderboard WHERE tournament_id = %s", (tid,))
                execute_db("DELETE FROM matches WHERE tournament_id = %s", (tid,))
                execute_db("DELETE FROM admin_tournament_assignments WHERE tournament_id = %s", (tid,))
                execute_db("DELETE FROM team_players WHERE team_id IN (SELECT id FROM teams WHERE tournament_id = %s)", (tid,))
                execute_db("DELETE FROM teams WHERE tournament_id = %s", (tid,))
                execute_db("DELETE FROM tournaments WHERE id = %s", (tid,))

    # --------------------------------------------------------------------------
    # 1. UNAUTHORIZED / GUEST ACCESS
    # --------------------------------------------------------------------------
    def test_guest_cannot_delete_scoreboard(self):
        """Guests cannot hit the delete scoreboard endpoint."""
        fresh_client = self.app.test_client()
        resp = fresh_client.post(f"/admin/matches/{self.match_1_id}/delete-scoreboard")
        # Must redirect to admin login
        self.assertIn(resp.status_code, (302, 401, 403))
        self.assertIn("/admin/login", resp.headers.get("Location", ""))

    # --------------------------------------------------------------------------
    # 2. PERMISSION RESTRICTION: UNASSIGNED TOURNAMENT
    # --------------------------------------------------------------------------
    def test_admin_cannot_delete_scoreboard_from_unassigned_tournament(self):
        """Normal admin cannot delete scoreboards from a tournament they are not assigned to."""
        with self.client.session_transaction() as sess:
            sess["admin_logged_in"] = True
            sess["admin_id"] = self.admin_id
            sess["admin_role"] = "admin"
            sess["admin_name"] = "Restricted Mgr"

        resp = self.client.post(
            f"/admin/matches/{self.match_b_id}/delete-scoreboard",
            headers={"X-Requested-With": "XMLHttpRequest"}
        )
        self.assertEqual(resp.status_code, 403)
        data = resp.get_json()
        self.assertFalse(data["success"])
        self.assertIn("Access denied", data["message"])

        # Ensure match_scores were NOT deleted
        score_check = query_db("SELECT COUNT(*) AS cnt FROM match_scores WHERE match_id = %s", (self.match_b_id,), one=True)
        self.assertEqual(score_check["cnt"], 1)

    # --------------------------------------------------------------------------
    # 3. AUTHORIZED ADMIN DELETING ASSIGNED SCOREBOARD
    # --------------------------------------------------------------------------
    def test_authorized_admin_can_delete_assigned_scoreboard(self):
        """Admin assigned to tournament can delete match scoreboard."""
        with self.client.session_transaction() as sess:
            sess["admin_logged_in"] = True
            sess["admin_id"] = self.admin_id
            sess["admin_role"] = "admin"
            sess["admin_name"] = "Restricted Mgr"

        resp = self.client.post(
            f"/admin/matches/{self.match_2_id}/delete-scoreboard",
            headers={"X-Requested-With": "XMLHttpRequest"}
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["success"])
        self.assertEqual(data["deleted_scores_count"], 1)

        # Match 2 scores are deleted
        m2_scores = query_db("SELECT COUNT(*) AS cnt FROM match_scores WHERE match_id = %s", (self.match_2_id,), one=True)
        self.assertEqual(m2_scores["cnt"], 0)

        # Match 2 status reverted from Completed to Scheduled
        m2 = Match.get_by_id(self.match_2_id)
        self.assertEqual(m2["status"], "Scheduled")

    # --------------------------------------------------------------------------
    # 4. SUPER ADMIN CAN DELETE ANY SCOREBOARD
    # --------------------------------------------------------------------------
    def test_superadmin_can_delete_any_scoreboard(self):
        """Superadmin can delete scoreboard from any tournament without explicit assignment."""
        with self.client.session_transaction() as sess:
            sess["admin_logged_in"] = True
            sess["admin_id"] = 1
            sess["admin_role"] = "superadmin"
            sess["admin_name"] = "Super Admin"

        resp = self.client.post(
            f"/admin/matches/{self.match_b_id}/delete-scoreboard",
            headers={"X-Requested-With": "XMLHttpRequest"}
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["success"])

        # Match B scores deleted
        mb_scores = query_db("SELECT COUNT(*) AS cnt FROM match_scores WHERE match_id = %s", (self.match_b_id,), one=True)
        self.assertEqual(mb_scores["cnt"], 0)

    # --------------------------------------------------------------------------
    # 5. LEADERBOARD RECALCULATION AFTER REMOVAL
    # --------------------------------------------------------------------------
    def test_leaderboard_recalculated_after_match_scoreboard_removal(self):
        """Leaderboard correctly aggregates remaining matches after one match scoreboard is deleted."""
        # Initial state: Match 1 (20 pts) + Match 2 (15 pts) = 35 pts
        lb_before = query_db("SELECT total_points, matches_played FROM leaderboard WHERE tournament_id = %s AND team_id = %s", (self.tourney_id, self.team_id), one=True)
        self.assertIsNotNone(lb_before)
        self.assertEqual(lb_before["total_points"], 35)
        self.assertEqual(lb_before["matches_played"], 2)

        # Delete Match 2 scoreboard
        res = Scoreboard.delete_match_scoreboard(self.match_2_id, self.tourney_id)
        self.assertTrue(res["success"])

        # Verify leaderboard is recalculated: only Match 1 (20 pts) remains
        lb_after = query_db("SELECT total_points, matches_played FROM leaderboard WHERE tournament_id = %s AND team_id = %s", (self.tourney_id, self.team_id), one=True)
        self.assertIsNotNone(lb_after)
        self.assertEqual(lb_after["total_points"], 20)
        self.assertEqual(lb_after["matches_played"], 1)

    # --------------------------------------------------------------------------
    # 6. DATABASE INTEGRITY
    # --------------------------------------------------------------------------
    def test_database_integrity_preserved_after_scoreboard_deletion(self):
        """Teams, User accounts, registrations, and Tournament records remain completely intact."""
        Scoreboard.delete_match_scoreboard(self.match_1_id, self.tourney_id)

        # User intact
        u = query_db("SELECT id, name FROM users WHERE id = %s", (self.user_id,), one=True)
        self.assertIsNotNone(u)
        self.assertEqual(u["name"], "Score Captain")

        # Team intact
        t = Team.get_by_id(self.team_id)
        self.assertIsNotNone(t)
        self.assertEqual(t["team_name"], "Cyber Dragons")

        # Roster intact
        players = Team.get_players(self.team_id)
        self.assertEqual(len(players), 2)

        # Tournament intact
        tourney = Tournament.get_by_id(self.tourney_id)
        self.assertIsNotNone(tourney)

        # Match records intact
        m1 = Match.get_by_id(self.match_1_id)
        self.assertIsNotNone(m1)

    # --------------------------------------------------------------------------
    # 7. CLEAR ENTIRE TOURNAMENT SCOREBOARD
    # --------------------------------------------------------------------------
    def test_delete_tournament_scoreboard_clears_all_scores_and_standings(self):
        """Deleting tournament scoreboard removes all match scores and clears leaderboard."""
        with self.client.session_transaction() as sess:
            sess["admin_logged_in"] = True
            sess["admin_id"] = 1
            sess["admin_role"] = "superadmin"
            sess["admin_name"] = "Super Admin"

        resp = self.client.post(
            f"/admin/tournaments/{self.tourney_id}/delete-scoreboard",
            headers={"X-Requested-With": "XMLHttpRequest"}
        )
        self.assertEqual(resp.status_code, 200)

        # Match scores count is 0
        ms_cnt = query_db("SELECT COUNT(*) AS cnt FROM match_scores WHERE tournament_id = %s", (self.tourney_id,), one=True)
        self.assertEqual(ms_cnt["cnt"], 0)

        # Leaderboard count is 0
        lb_cnt = query_db("SELECT COUNT(*) AS cnt FROM leaderboard WHERE tournament_id = %s", (self.tourney_id,), one=True)
        self.assertEqual(lb_cnt["cnt"], 0)

        # Teams still intact
        team_check = Team.get_by_id(self.team_id)
        self.assertIsNotNone(team_check)

    # --------------------------------------------------------------------------
    # 8. UI CONFIRMATION MODALS IN ADMIN MATCHES & LEADERBOARD
    # --------------------------------------------------------------------------
    def test_ui_contains_delete_buttons_and_confirmation_modals(self):
        """Admin matches and leaderboard HTML pages contain delete actions and confirmation dialogs."""
        with self.client.session_transaction() as sess:
            sess["admin_logged_in"] = True
            sess["admin_id"] = 1
            sess["admin_role"] = "superadmin"
            sess["admin_name"] = "Super Admin"

        # 1. Matches page
        resp_matches = self.client.get(f"/admin/matches?tournament_id={self.tourney_id}")
        self.assertEqual(resp_matches.status_code, 200)
        html_matches = resp_matches.get_data(as_text=True)
        self.assertIn("Delete Scores", html_matches)
        self.assertIn(f"deleteScoreboardModal{self.match_1_id}", html_matches)
        self.assertIn("Confirm & Delete Scoreboard", html_matches)
        self.assertIn("Critical Warning", html_matches)

        # 2. Leaderboard page
        resp_lb = self.client.get(f"/admin/leaderboard?tournament_id={self.tourney_id}")
        self.assertEqual(resp_lb.status_code, 200)
        html_lb = resp_lb.get_data(as_text=True)
        self.assertIn("Clear Standings", html_lb)
        self.assertIn("clearAllScoresModal", html_lb)
        self.assertIn("Delete Scoreboard", html_lb)
        self.assertIn("Match Scoreboards & Results", html_lb)

    # --------------------------------------------------------------------------
    # 9. PUBLIC LEADERBOARD & MODAL THEMING STYLES INTEGRITY
    # --------------------------------------------------------------------------
    def test_leaderboard_and_team_modal_theming_integrity(self):
        """Verify public leaderboard page and modal markup have proper theme classes."""
        resp = self.client.get(f"/leaderboard?tournament_id={self.tourney_id}")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        # Main leaderboard table structure
        self.assertIn("leaderboard-table", html)
        self.assertIn("team-row-name", html)
        self.assertIn("teamDetailsModal", html)
        self.assertIn("team-modal-table", html)
        self.assertIn("kills-val", html)
        self.assertIn("damage-val", html)



if __name__ == "__main__":
    unittest.main()
