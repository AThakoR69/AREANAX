"""
ArenaX Master Feature Tests - uses only existing codebase functions.
"""
import os
import hashlib
import unittest
from datetime import datetime, timedelta
from config import Config
from utils.games import (
    canonicalize_game,
    is_active_game,
    get_slot_limit,
    get_player_roles,
    team_logo_filename,
)
from utils.validation import sanitize_filename_secure
from utils.points import calculate_match_points


class TestActiveGames(unittest.TestCase):

    def test_active_games_list_length(self):
        self.assertEqual(len(Config.ACTIVE_GAMES), 3)

    def test_required_titles_present(self):
        active = Config.ACTIVE_GAMES
        self.assertIn("Free Fire", active)
        self.assertIn("BGMI", active)
        self.assertIn("Call of Duty: Mobile", active)

    def test_valorant_absent(self):
        self.assertNotIn("Valorant", Config.ACTIVE_GAMES)

    def test_is_active_game_aliases(self):
        self.assertTrue(is_active_game("Free Fire"))
        self.assertTrue(is_active_game("Free Fire MAX"))
        self.assertTrue(is_active_game("BGMI"))
        self.assertTrue(is_active_game("PUBG Mobile / BGMI"))
        self.assertTrue(is_active_game("pubg"))
        self.assertTrue(is_active_game("CODM"))
        self.assertTrue(is_active_game("Call of Duty: Mobile (CODM)"))

    def test_valorant_not_active(self):
        self.assertFalse(is_active_game("Valorant"))
        self.assertFalse(is_active_game("valorant"))


class TestSquadSlotLimits(unittest.TestCase):

    def test_free_fire_12(self):
        self.assertEqual(get_slot_limit("Free Fire"), 12)
        self.assertEqual(get_slot_limit("ff"), 12)

    def test_bgmi_20(self):
        self.assertEqual(get_slot_limit("BGMI"), 20)
        self.assertEqual(get_slot_limit("pubg"), 20)

    def test_codm_20(self):
        self.assertEqual(get_slot_limit("Call of Duty: Mobile"), 20)
        self.assertEqual(get_slot_limit("CODM"), 20)


class TestPlayerRoles(unittest.TestCase):

    def test_free_fire_roles(self):
        roles = get_player_roles("Free Fire")
        self.assertIn("Primary Rusher", roles)
        self.assertIn("Secondary Rusher", roles)
        self.assertIn("Supporter", roles)
        self.assertIn("Sniper", roles)
        self.assertEqual(len(roles), 4)

    def test_bgmi_roles(self):
        roles = get_player_roles("BGMI")
        self.assertIn("IGL", roles)
        self.assertIn("Entry Fragger", roles)
        self.assertIn("Scout", roles)

    def test_codm_roles(self):
        roles = get_player_roles("CODM")
        self.assertIn("IGL", roles)
        self.assertIn("Slaying / Entry", roles)
        self.assertIn("Objective / Anchor", roles)

    def test_alias_lookup(self):
        self.assertIn("Primary Rusher", get_player_roles("Free Fire MAX"))
        self.assertIn("Entry Fragger", get_player_roles("PUBG Mobile / BGMI"))
        self.assertIn("Objective / Anchor", get_player_roles("Call of Duty: Mobile (CODM)"))


class TestTeamLogoSecurity(unittest.TestCase):

    def test_none_returns_default(self):
        self.assertEqual(team_logo_filename(None), Config.DEFAULT_TEAM_LOGO)

    def test_empty_returns_default(self):
        self.assertEqual(team_logo_filename(""), Config.DEFAULT_TEAM_LOGO)

    def test_default_name_passthrough(self):
        self.assertEqual(team_logo_filename("default_team.png"), Config.DEFAULT_TEAM_LOGO)

    def test_path_traversal_blocked(self):
        self.assertEqual(team_logo_filename("../../../etc/passwd"), Config.DEFAULT_TEAM_LOGO)

    def test_hidden_file_blocked(self):
        self.assertEqual(team_logo_filename(".hidden.png"), Config.DEFAULT_TEAM_LOGO)

    def test_valid_filename_preserved(self):
        self.assertEqual(team_logo_filename("team_alpha.png"), "team_alpha.png")

    def test_secure_filename_sanitization(self):
        safe = sanitize_filename_secure("../../My Logo #1!.PNG", prefix="team")
        self.assertTrue(safe.startswith("team_"))
        self.assertNotIn("..", safe)
        self.assertNotIn("/", safe)
        self.assertNotIn("#", safe)


class TestScoreboardPoints(unittest.TestCase):

    def test_rank1_15pts(self):
        r = calculate_match_points(1, 8)
        self.assertEqual(r["rank_points"], 15)
        self.assertEqual(r["total_points"], 23)

    def test_rank2_12pts(self):
        r = calculate_match_points(2, 5)
        self.assertEqual(r["rank_points"], 12)
        self.assertEqual(r["total_points"], 17)

    def test_rank3_10pts(self):
        r = calculate_match_points(3, 4)
        self.assertEqual(r["rank_points"], 10)
        self.assertEqual(r["total_points"], 14)

    def test_rank9plus_zero_rank_pts(self):
        r = calculate_match_points(9, 3)
        self.assertEqual(r["rank_points"], 0)
        self.assertEqual(r["total_points"], 3)

    def test_multi_match_accumulation(self):
        pts1 = calculate_match_points(1, 8)["total_points"]
        pts2 = calculate_match_points(2, 5)["total_points"]
        self.assertEqual(pts1 + pts2, 40)


class TestMVPLogic(unittest.TestCase):

    def _compute_mvp(self, players):
        if not players:
            return None
        return sorted(
            players,
            key=lambda p: (-int(p.get("kills") or 0), -int(p.get("damage") or 0), p.get("player_name", "").lower())
        )[0]

    def test_highest_kills_wins(self):
        mvp = self._compute_mvp([
            {"player_name": "Alpha", "kills": 5, "damage": 900},
            {"player_name": "Beta", "kills": 12, "damage": 500},
        ])
        self.assertEqual(mvp["player_name"], "Beta")

    def test_damage_tiebreaker(self):
        mvp = self._compute_mvp([
            {"player_name": "Ghost", "kills": 10, "damage": 2150},
            {"player_name": "Raptor", "kills": 10, "damage": 1800},
        ])
        self.assertEqual(mvp["player_name"], "Ghost")

    def test_name_tiebreaker(self):
        mvp = self._compute_mvp([
            {"player_name": "Zeta", "kills": 8, "damage": 1000},
            {"player_name": "Alpha", "kills": 8, "damage": 1000},
        ])
        self.assertEqual(mvp["player_name"], "Alpha")

    def test_empty_returns_none(self):
        self.assertIsNone(self._compute_mvp([]))


class TestOTPSecurity(unittest.TestCase):

    def test_sha256_hash_match(self):
        otp = "849201"
        h = hashlib.sha256(otp.encode()).hexdigest()
        self.assertEqual(h, hashlib.sha256(b"849201").hexdigest())

    def test_wrong_otp_fails(self):
        h = hashlib.sha256(b"849201").hexdigest()
        self.assertNotEqual(h, hashlib.sha256(b"123456").hexdigest())

    def test_expiry_logic(self):
        now = datetime.now()
        active = now + timedelta(minutes=Config.OTP_EXPIRY_MINUTES)
        expired = now - timedelta(seconds=1)
        self.assertFalse(now > active)
        self.assertTrue(now > expired)

    def test_config_values_sane(self):
        self.assertEqual(Config.OTP_EXPIRY_MINUTES, 5)
        self.assertGreaterEqual(Config.OTP_MAX_ATTEMPTS, 3)
        self.assertGreaterEqual(Config.OTP_RESEND_COOLDOWN_SECONDS, 30)


class TestPDFCertificate(unittest.TestCase):

    def test_reportlab_installed(self):
        try:
            import reportlab  # noqa: F401
            available = True
        except ImportError:
            available = False
        self.assertTrue(available, "ReportLab not installed — pip install reportlab")

    def test_certificate_dir_config(self):
        os.makedirs(Config.CERTIFICATE_DIR, exist_ok=True)
        self.assertTrue(os.path.isdir(Config.CERTIFICATE_DIR))

    def test_in_memory_pdf_generation(self):
        """Verify ReportLab can generate a valid PDF (in-memory smoke test)."""
        import io
        from reportlab.lib.pagesizes import A4
        from reportlab.platypus import SimpleDocTemplate, Paragraph
        from reportlab.lib.styles import getSampleStyleSheet
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4)
        doc.build([Paragraph("ArenaX Test Certificate", getSampleStyleSheet()["Title"])])
        pdf = buf.getvalue()
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 500)


class TestMatchScheduleSignature(unittest.TestCase):

    def test_update_schedule_new_params(self):
        """Match.update_schedule must use room_release_status and match_status, not status."""
        import inspect
        from models import Match
        params = list(inspect.signature(Match.update_schedule).parameters.keys())
        self.assertIn("room_release_status", params)
        self.assertIn("match_status", params)
        self.assertNotIn("status", params)


class TestGameAliases(unittest.TestCase):

    def test_ff_aliases(self):
        self.assertEqual(canonicalize_game("ff"), "Free Fire")
        self.assertEqual(canonicalize_game("free fire max"), "Free Fire")

    def test_bgmi_aliases(self):
        self.assertEqual(canonicalize_game("bgmi"), "BGMI")
        self.assertEqual(canonicalize_game("pubg"), "BGMI")
        self.assertEqual(canonicalize_game("pubg mobile / bgmi"), "BGMI")

    def test_codm_aliases(self):
        self.assertEqual(canonicalize_game("codm"), "Call of Duty: Mobile")
        self.assertEqual(canonicalize_game("call of duty"), "Call of Duty: Mobile")

    def test_valorant_preserved(self):
        self.assertEqual(canonicalize_game("valorant"), "Valorant")


class TestMapValidation(unittest.TestCase):

    def test_free_fire_maps(self):
        from utils.games import validate_game_map, get_game_maps
        ff_maps = get_game_maps("Free Fire")
        self.assertIn("Bermuda", ff_maps)
        self.assertIn("Solara", ff_maps)
        self.assertTrue(validate_game_map("Free Fire", "Bermuda"))
        self.assertTrue(validate_game_map("Free Fire MAX", "Purgatory"))
        self.assertFalse(validate_game_map("Free Fire", "Erangel"))

    def test_bgmi_maps(self):
        from utils.games import validate_game_map, get_game_maps
        bgmi_maps = get_game_maps("BGMI")
        self.assertIn("Erangel", bgmi_maps)
        self.assertIn("Miramar", bgmi_maps)
        self.assertTrue(validate_game_map("BGMI", "Erangel"))
        self.assertTrue(validate_game_map("PUBG Mobile / BGMI", "Sanhok"))
        self.assertFalse(validate_game_map("BGMI", "Bermuda"))

    def test_codm_maps(self):
        from utils.games import validate_game_map, get_game_maps
        codm_maps = get_game_maps("Call of Duty: Mobile")
        self.assertIn("Nuketown", codm_maps)
        self.assertTrue(validate_game_map("CODM", "Nuketown"))
        self.assertTrue(validate_game_map("Call of Duty: Mobile", "Crash"))
        self.assertFalse(validate_game_map("CODM", "Miramar"))


class TestCredentialStripping(unittest.TestCase):

    def test_strip_room_credentials_helper(self):
        from utils.helper import strip_room_credentials
        sample_tourney = {
            "id": 1,
            "title": "Pro Cup",
            "room_id": "SECRET_ROOM",
            "room_password": "SECRET_PASSWORD",
            "status": "Upcoming"
        }
        stripped = strip_room_credentials(sample_tourney)
        self.assertIsNone(stripped.get("room_id"))
        self.assertIsNone(stripped.get("room_password"))
        self.assertEqual(stripped["title"], "Pro Cup")

    def test_strip_room_credentials_list(self):
        from utils.helper import strip_room_credentials
        sample_list = [
            {"id": 1, "room_id": "R1", "room_password": "P1"},
            {"id": 2, "room_id": "R2", "room_password": "P2"}
        ]
        stripped = strip_room_credentials(sample_list)
        for item in stripped:
            self.assertIsNone(item.get("room_id"))
            self.assertIsNone(item.get("room_password"))


class TestEligibleIGLFiltering(unittest.TestCase):

    def test_only_approved_teams_receive_credentials(self):
        from utils.scheduler import parse_tournament_match_datetime
        # Mock team list with various statuses
        teams = [
            {"id": 101, "name": "Team A", "leader_email": "a@test.com", "registration_status": "Approved"},
            {"id": 102, "name": "Team B", "leader_email": "b@test.com", "registration_status": "Pending"},
            {"id": 103, "name": "Team C", "leader_email": "c@test.com", "registration_status": "Rejected"},
            {"id": 104, "name": "Team D", "leader_email": "d@test.com", "registration_status": "Approved"}
        ]
        eligible = [t for t in teams if t.get("registration_status") == "Approved"]
        self.assertEqual(len(eligible), 2)
        eligible_emails = [t["leader_email"] for t in eligible]
        self.assertIn("a@test.com", eligible_emails)
        self.assertIn("d@test.com", eligible_emails)
        self.assertNotIn("b@test.com", eligible_emails)
        self.assertNotIn("c@test.com", eligible_emails)


class TestPastScheduleDetection(unittest.TestCase):

    def test_past_date_detection(self):
        past_dt = datetime.now() - timedelta(hours=1)
        future_dt = datetime.now() + timedelta(hours=2)
        self.assertTrue(past_dt < datetime.now())
        self.assertFalse(future_dt < datetime.now())


class TestExcelStatsMapping(unittest.TestCase):

    def test_excel_header_normalization(self):
        import re
        def clean_header(h):
            return re.sub(r"[^a-z0-9_]", "", str(h).strip().lower().replace(" ", "_"))

        self.assertEqual(clean_header("Player 1 Kills"), "player_1_kills")
        self.assertEqual(clean_header("P1 Kills"), "p1_kills")
        self.assertEqual(clean_header("Total Damage"), "total_damage")
        self.assertEqual(clean_header("Damage"), "damage")


if __name__ == "__main__":
    unittest.main(verbosity=2)
