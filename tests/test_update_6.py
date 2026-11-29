import os
import openpyxl
import pytest
from app import create_app
from models import Tournament, Match, Team, Leaderboard
from utils.db import query_db, execute_db
from utils.excel_export import generate_match_score_template, SCORE_TEMPLATE_HEADERS
from utils.excel_import import parse_score_rows, save_score_rows
from utils.standings import get_overall_standings, get_match_standings
from utils.games import get_game_winner_term, format_game_wins, get_player_roles

@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    app.config["SERVER_NAME"] = "localhost"
    with app.test_client() as test_client:
        with app.app_context():
            yield test_client

def login_as_superadmin(client):
    with client.session_transaction() as sess:
        sess["admin_logged_in"] = True
        sess["admin_id"] = 1
        sess["admin_role"] = "superadmin"
        sess["admin_username"] = "superadmin"

def login_as_user(client, user_id=1):
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["user_email"] = "player1@arenax.com"
        sess["user_name"] = "ProGamer"


class TestUpdate6Features:

    def test_excel_template_structure_and_population(self):
        """1. Verify the 15-column template headers and dynamic roster population."""
        # Check exact headers (updated for Update 8.0 — added Player N Kills columns)
        expected_headers = [
            "Rank", "Team Name", "Team Kills",
            "Player 1", "Player 1 Kills", "Player 1 Damage",
            "Player 2", "Player 2 Kills", "Player 2 Damage",
            "Player 3", "Player 3 Kills", "Player 3 Damage",
            "Player 4", "Player 4 Kills", "Player 4 Damage"
        ]
        assert SCORE_TEMPLATE_HEADERS == expected_headers

        # Create a test tournament and registered team with 3 players (fewer than 4)
        t_id = Tournament.create(
            title="Test Update 6 Tourney",
            game="BGMI",
            description="Testing template",
            banner_image="default.jpg",
            entry_fee=0,
            prize_pool=1000,
            slots=20,
            match_format=2,
            match_date="2026-12-01",
            match_time="18:00",
            rules="Standard"
        )
        team_id = Team.create(
            tournament_id=t_id,
            user_id=1,
            team_name="ALPHA SQUAD",
            leader_name="Alpha Leader",
            leader_email="alpha@arenax.com",
            leader_uid="UID12345",
            leader_phone="9876543210"
        )
        Team.add_players(team_id, [
            {"name": "AlphaOne", "uid": "UID101", "role": "IGL"},
            {"name": "AlphaTwo", "uid": "UID102", "role": "Assaulter"},
            {"name": "AlphaThree", "uid": "UID103", "role": "Support"}
        ])

        # Generate template for this tournament
        template_path = generate_match_score_template(tournament_id=t_id)
        assert os.path.exists(template_path)

        wb = openpyxl.load_workbook(template_path)
        ws = wb["Match Scores"]

        # Check headers on row 1 — 15 columns
        row1 = [ws.cell(row=1, column=c).value for c in range(1, 16)]
        assert row1 == expected_headers

        # Check populated data on row 2 (15-column layout)
        # A(1): Rank (blank)
        assert ws.cell(row=2, column=1).value is None
        # B(2): Team Name
        assert ws.cell(row=2, column=2).value == "ALPHA SQUAD"
        # C(3): Team Kills (blank)
        assert ws.cell(row=2, column=3).value is None
        # D(4): Player 1 name
        assert ws.cell(row=2, column=4).value == "AlphaOne"
        # E(5): Player 1 Kills (blank)
        assert ws.cell(row=2, column=5).value is None
        # F(6): Player 1 Damage (blank)
        assert ws.cell(row=2, column=6).value is None
        # G(7): Player 2 name
        assert ws.cell(row=2, column=7).value == "AlphaTwo"
        # H(8): Player 2 Kills (blank)
        assert ws.cell(row=2, column=8).value is None
        # I(9): Player 2 Damage (blank)
        assert ws.cell(row=2, column=9).value is None
        # J(10): Player 3 name
        assert ws.cell(row=2, column=10).value == "AlphaThree"
        # K(11): Player 3 Kills (blank)
        assert ws.cell(row=2, column=11).value is None
        # L(12): Player 3 Damage (blank)
        assert ws.cell(row=2, column=12).value is None
        # M(13): Player 4 name (blank — team has 3 players)
        assert ws.cell(row=2, column=13).value is None
        # N(14): Player 4 Kills (blank)
        assert ws.cell(row=2, column=14).value is None
        # O(15): Player 4 Damage (blank)
        assert ws.cell(row=2, column=15).value is None

        # Clean up
        execute_db("DELETE FROM team_players WHERE team_id = %s", (team_id,))
        execute_db("DELETE FROM teams WHERE id = %s", (team_id,))
        execute_db("DELETE FROM matches WHERE tournament_id = %s", (t_id,))
        execute_db("DELETE FROM tournaments WHERE id = %s", (t_id,))

    def test_excel_import_automatic_rank_sorting(self, client, tmp_path):
        """1.F Verify Excel import automatically sorts rows in ascending order by Rank."""
        t_id = Tournament.create(
            title="Sort Test Tourney",
            game="BGMI",
            description="Testing sorting",
            banner_image="default.jpg",
            entry_fee=0,
            prize_pool=1000,
            slots=20,
            match_format=1,
            match_date="2026-12-01",
            match_time="18:00",
            rules="Standard"
        )
        match_id = Match.create(t_id, 1, "Erangel")

        # Create 3 teams
        teams_data = [("TEAM THREE", 3), ("TEAM ONE", 1), ("TEAM TWO", 2)]
        team_ids = {}
        for name, rk in teams_data:
            tid = Team.create(
                tournament_id=t_id,
                user_id=rk,
                team_name=name,
                leader_name=f"Leader {name}",
                leader_email=f"{name.lower().replace(' ', '')}@arenax.com",
                leader_uid=f"UID{rk}000",
                leader_phone="9876543210"
            )
            Team.add_players(tid, [{"name": f"P1_{name}", "uid": f"PUID{rk}000", "role": "IGL"}])
            team_ids[name] = tid

        # Build an Excel file with teams in out-of-order ranks: 3, 1, 2
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Match Scores"
        ws.append(SCORE_TEMPLATE_HEADERS)
        ws.append([3, "TEAM THREE", 2, "P1_TEAM THREE", 150, None, None, None, None, None, None])
        ws.append([1, "TEAM ONE", 10, "P1_TEAM ONE", 1200, None, None, None, None, None, None])
        ws.append([2, "TEAM TWO", 5, "P1_TEAM TWO", 500, None, None, None, None, None, None])

        excel_file = os.path.join(tmp_path, "out_of_order_scores.xlsx")
        wb.save(excel_file)

        # Parse file
        parsed = parse_score_rows(excel_file, t_id, match_id)
        assert len(parsed["errors"]) == 0
        rows = parsed["rows"]
        assert len(rows) == 3

        # Verify sorted ascending by Rank: 1, 2, 3
        assert rows[0]["rank"] == 1
        assert rows[0]["team_name"] == "TEAM ONE"
        assert rows[1]["rank"] == 2
        assert rows[1]["team_name"] == "TEAM TWO"
        assert rows[2]["rank"] == 3
        assert rows[2]["team_name"] == "TEAM THREE"

        # Save score rows
        res = save_score_rows(rows, t_id, match_id)
        assert res["success"] is True

        # Verify match_scores are in rank order
        standings = get_match_standings(t_id, match_id)
        assert len(standings) == 3
        assert standings[0]["final_rank"] == 1
        assert standings[0]["team_name"] == "TEAM ONE"
        assert standings[0]["is_winner"] is True
        assert standings[1]["final_rank"] == 2
        assert standings[1]["is_winner"] is False
        assert standings[2]["final_rank"] == 3
        assert standings[2]["is_winner"] is False

        # Clean up
        execute_db("DELETE FROM player_match_scores WHERE tournament_id = %s", (t_id,))
        execute_db("DELETE FROM match_scores WHERE tournament_id = %s", (t_id,))
        execute_db("DELETE FROM leaderboard WHERE tournament_id = %s", (t_id,))
        for tid in team_ids.values():
            execute_db("DELETE FROM team_players WHERE team_id = %s", (tid,))
            execute_db("DELETE FROM teams WHERE id = %s", (tid,))
        execute_db("DELETE FROM matches WHERE tournament_id = %s", (t_id,))
        execute_db("DELETE FROM tournaments WHERE id = %s", (t_id,))

    def test_single_match_winner_trophy(self, client):
        """2. Verify that Rank 1 team has winner flag and trophy indicator."""
        t_id = Tournament.create(
            title="Trophy Test Tourney",
            game="Free Fire",
            description="Testing trophy",
            banner_image="default.jpg",
            entry_fee=0,
            prize_pool=1000,
            slots=12,
            match_format=1,
            match_date="2026-12-01",
            match_time="18:00",
            rules="Standard"
        )
        match_id = Match.create(t_id, 1, "Bermuda")
        tid1 = Team.create(t_id, 1, "WINNER TEAM", "Leader 1", "win@arenax.com", "W1000", "9876543210")
        tid2 = Team.create(t_id, 2, "RUNNER UP", "Leader 2", "run@arenax.com", "R1000", "9876543210")

        # Save match scores
        execute_db("INSERT INTO match_scores (match_id, tournament_id, team_id, rank, rank_points, kills, kill_points, total_points) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                   (match_id, t_id, tid1, 1, 15, 8, 8, 23))
        execute_db("INSERT INTO match_scores (match_id, tournament_id, team_id, rank, rank_points, kills, kill_points, total_points) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                   (match_id, t_id, tid2, 2, 12, 4, 4, 16))

        standings = get_match_standings(t_id, match_id)
        assert len(standings) == 2
        # Winner has is_winner True
        assert standings[0]["final_rank"] == 1
        assert standings[0]["is_winner"] is True
        assert standings[0]["team_name"] == "WINNER TEAM"
        # Other team has is_winner False
        assert standings[1]["final_rank"] == 2
        assert standings[1]["is_winner"] is False

        # Clean up
        execute_db("DELETE FROM match_scores WHERE tournament_id = %s", (t_id,))
        execute_db("DELETE FROM teams WHERE id IN (%s, %s)", (tid1, tid2))
        execute_db("DELETE FROM matches WHERE tournament_id = %s", (t_id,))
        execute_db("DELETE FROM tournaments WHERE id = %s", (t_id,))

    def test_overall_scoreboard_win_counts_and_terminology(self, client):
        """3. Verify game-specific winner terminology and cumulative win counting."""
        # 3.A Terminology
        assert get_game_winner_term("Free Fire") == "BOOYAH!"
        assert get_game_winner_term("Free Fire MAX") == "BOOYAH!"
        assert get_game_winner_term("BGMI") == "WWCD"
        assert get_game_winner_term("PUBG Mobile / BGMI") == "WWCD"
        assert get_game_winner_term("Call of Duty: Mobile") == "VICTORY"
        assert get_game_winner_term("CODM") == "VICTORY"

        # 3.B Formatting
        assert format_game_wins("Free Fire", 3) == "BOOYAH! × 3"
        assert format_game_wins("BGMI", 2) == "WWCD × 2"
        assert format_game_wins("Call of Duty: Mobile", 4) == "VICTORY × 4"

        # 3.C Multi-match tournament calculation
        t_id = Tournament.create(
            title="Multi Match Wins Tourney",
            game="BGMI",
            description="Testing wins calculation",
            banner_image="default.jpg",
            entry_fee=0,
            prize_pool=5000,
            slots=20,
            match_format=3,
            match_date="2026-12-01",
            match_time="18:00",
            rules="Standard"
        )
        m1 = Match.create(t_id, 1, "Erangel")
        m2 = Match.create(t_id, 2, "Miramar")
        m3 = Match.create(t_id, 3, "Sanhok")

        t_total = Team.create(t_id, 1, "TOTAL GAMING", "TG Leader", "tg@arenax.com", "TG1000", "9876543210")
        t_alpha = Team.create(t_id, 2, "TEAM ALPHA", "Alpha Leader", "ta@arenax.com", "TA1000", "9876543210")
        t_beta = Team.create(t_id, 3, "TEAM BETA", "Beta Leader", "tb@arenax.com", "TB1000", "9876543210")

        # Match 1: TOTAL GAMING (1st), TEAM ALPHA (2nd), TEAM BETA (3rd)
        execute_db("INSERT INTO match_scores (match_id, tournament_id, team_id, rank, rank_points, kills, kill_points, total_points) VALUES (%s, %s, %s, 1, 15, 5, 5, 20)", (m1, t_id, t_total))
        execute_db("INSERT INTO match_scores (match_id, tournament_id, team_id, rank, rank_points, kills, kill_points, total_points) VALUES (%s, %s, %s, 2, 12, 3, 3, 15)", (m1, t_id, t_alpha))
        execute_db("INSERT INTO match_scores (match_id, tournament_id, team_id, rank, rank_points, kills, kill_points, total_points) VALUES (%s, %s, %s, 3, 10, 2, 2, 12)", (m1, t_id, t_beta))

        # Match 2: TEAM ALPHA (1st), TEAM BETA (2nd), TOTAL GAMING (3rd)
        execute_db("INSERT INTO match_scores (match_id, tournament_id, team_id, rank, rank_points, kills, kill_points, total_points) VALUES (%s, %s, %s, 1, 15, 6, 6, 21)", (m2, t_id, t_alpha))
        execute_db("INSERT INTO match_scores (match_id, tournament_id, team_id, rank, rank_points, kills, kill_points, total_points) VALUES (%s, %s, %s, 2, 12, 4, 4, 16)", (m2, t_id, t_beta))
        execute_db("INSERT INTO match_scores (match_id, tournament_id, team_id, rank, rank_points, kills, kill_points, total_points) VALUES (%s, %s, %s, 3, 10, 1, 1, 11)", (m2, t_id, t_total))

        # Match 3: TOTAL GAMING (1st), TEAM BETA (2nd), TEAM ALPHA (3rd)
        execute_db("INSERT INTO match_scores (match_id, tournament_id, team_id, rank, rank_points, kills, kill_points, total_points) VALUES (%s, %s, %s, 1, 15, 7, 7, 22)", (m3, t_id, t_total))
        execute_db("INSERT INTO match_scores (match_id, tournament_id, team_id, rank, rank_points, kills, kill_points, total_points) VALUES (%s, %s, %s, 2, 12, 3, 3, 15)", (m3, t_id, t_beta))
        execute_db("INSERT INTO match_scores (match_id, tournament_id, team_id, rank, rank_points, kills, kill_points, total_points) VALUES (%s, %s, %s, 3, 10, 2, 2, 12)", (m3, t_id, t_alpha))

        from utils.points import recalculate_tournament_leaderboard
        recalculate_tournament_leaderboard(t_id)

        overall = get_overall_standings(t_id)
        assert len(overall) == 3
        scores_by_team = {r["team_name"]: r for r in overall}

        # Expected: TOTAL GAMING 2 wins (WWCD × 2), TEAM ALPHA 1 win (WWCD × 1), TEAM BETA 0 wins (WWCD × 0)
        assert scores_by_team["TOTAL GAMING"]["wins"] == 2
        assert scores_by_team["TOTAL GAMING"]["wins_display"] == "WWCD × 2"

        assert scores_by_team["TEAM ALPHA"]["wins"] == 1
        assert scores_by_team["TEAM ALPHA"]["wins_display"] == "WWCD × 1"

        assert scores_by_team["TEAM BETA"]["wins"] == 0
        assert scores_by_team["TEAM BETA"]["wins_display"] == "WWCD × 0"

        # Clean up
        execute_db("DELETE FROM match_scores WHERE tournament_id = %s", (t_id,))
        execute_db("DELETE FROM leaderboard WHERE tournament_id = %s", (t_id,))
        execute_db("DELETE FROM teams WHERE id IN (%s, %s, %s)", (t_total, t_alpha, t_beta))
        execute_db("DELETE FROM matches WHERE tournament_id = %s", (t_id,))
        execute_db("DELETE FROM tournaments WHERE id = %s", (t_id,))

    def test_bgmi_squad_registration_role_igl_exclusivity(self, client):
        """4. Verify that in BGMI squad registration, Player 1 is IGL and squad members cannot select IGL."""
        login_as_user(client)

        t_id = Tournament.create(
            title="BGMI Squad Reg Test",
            game="BGMI",
            description="Testing roles",
            banner_image="default.jpg",
            entry_fee=0,
            prize_pool=1000,
            slots=20,
            match_format=1,
            match_date="2026-12-01",
            match_time="18:00",
            rules="Standard"
        )

        # GET registration page -> verify UI context
        resp = client.get(f"/tournaments/{t_id}/register")
        assert resp.status_code == 200
        # Check that Player 1 is designated IGL
        assert b"IGL (Designated Captain)" in resp.data

        # Attempt POST registration where a squad member (Player 2) tries to select IGL -> blocked
        post_data = {
            "team_name": "TEST BGMI ROSTER",
            "leader_name": "Captain Pro",
            "leader_email": "captain@arenax.com",
            "leader_uid": "BGMI1001",
            "leader_phone": "9876543210",
            "player_name[]": ["Captain Pro", "Member Two", "Member Three", "Member Four"],
            "player_uid[]": ["BGMI1001", "BGMI1002", "BGMI1003", "BGMI1004"],
            "player_role[]": ["IGL", "IGL", "Assaulter", "Support"]  # Player 2 attempted IGL
        }
        resp_post = client.post(f"/tournaments/{t_id}/register", data=post_data, follow_redirects=True)
        assert b"IGL role is exclusively reserved for the squad captain" in resp_post.data

        # Valid registration: Player 1 = IGL, others = Assaulter, Support, Scout
        valid_post = {
            "team_name": "TEST BGMI ROSTER",
            "leader_name": "Captain Pro",
            "leader_email": "captain@arenax.com",
            "leader_uid": "BGMI1001",
            "leader_phone": "9876543210",
            "player_name[]": ["Captain Pro", "Member Two", "Member Three", "Member Four"],
            "player_uid[]": ["BGMI1001", "BGMI1002", "BGMI1003", "BGMI1004"],
            "player_role[]": ["IGL", "Entry Fragger", "Assaulter", "Support"]
        }
        resp_valid = client.post(f"/tournaments/{t_id}/register", data=valid_post, follow_redirects=True)
        assert resp_valid.status_code == 200
        assert b"registered successfully" in resp_valid.data

        # Verify database stored roles correctly
        created_team = query_db("SELECT id FROM teams WHERE tournament_id = %s", (t_id,), one=True)
        assert created_team is not None
        saved_players = query_db("SELECT player_name, player_role FROM team_players WHERE team_id = %s ORDER BY id ASC", (created_team["id"],))
        assert len(saved_players) == 4
        assert saved_players[0]["player_role"] == "IGL"   
        assert saved_players[1]["player_role"] == "Entry Fragger"
        assert saved_players[2]["player_role"] == "Assaulter"
        assert saved_players[3]["player_role"] == "Support"

        # Clean up
        execute_db("DELETE FROM team_players WHERE team_id = %s", (created_team["id"],))
        execute_db("DELETE FROM teams WHERE id = %s", (created_team["id"],))
        execute_db("DELETE FROM matches WHERE tournament_id = %s", (t_id,))
        execute_db("DELETE FROM tournaments WHERE id = %s", (t_id,))
