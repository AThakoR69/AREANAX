import os
import hashlib
import hmac
from config import Config
from utils.db import query_db, execute_db, execute_many_db, get_db_cursor
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime


class User:
    """User / Player Data Model"""

    @staticmethod
    def get_by_id(user_id: int):
        user = query_db("SELECT * FROM users WHERE id = %s", (user_id,), one=True)
        if user:
            user["game_uids"] = UserGameUID.get_by_user(user_id)
        return user

    @staticmethod
    def get_by_email(email: str):
        user = query_db("SELECT * FROM users WHERE email = %s", (email.strip().lower(),), one=True)
        if user:
            user["game_uids"] = UserGameUID.get_by_user(user["id"])
        return user

    @staticmethod
    def get_by_google_id(google_id: str):
        if not google_id:
            return None
        user = query_db("SELECT * FROM users WHERE google_id = %s", (google_id.strip(),), one=True)
        if user:
            user["game_uids"] = UserGameUID.get_by_user(user["id"])
        return user

    @staticmethod
    def create(name: str, email: str, password: str = None, in_game_uid: str = None, contact: str = None, auth_provider: str = 'local', google_id: str = None, profile_pic: str = 'default_avatar.png', is_verified: int = None):
        if password:
            hashed_password = generate_password_hash(password)
        else:
            hashed_password = None

        if is_verified is None:
            is_verified = 1 if auth_provider == "google" else 0

        user_id, _ = execute_db(
            """
            INSERT INTO users (name, email, password_hash, in_game_uid, contact, auth_provider, google_id, profile_pic, is_verified)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (name.strip(), email.strip().lower(), hashed_password, in_game_uid, contact, auth_provider, google_id, profile_pic, is_verified)
        )
        return user_id

    @staticmethod
    def link_google_account(user_id: int, google_id: str):
        execute_db(
            "UPDATE users SET google_id = %s, auth_provider = 'google' WHERE id = %s",
            (google_id, user_id)
        )

    @staticmethod
    def verify_password(stored_hash: str, password: str) -> bool:
        if not stored_hash or not password:
            return False
        return check_password_hash(stored_hash, password)

    @staticmethod
    def update_profile(user_id: int, name: str, contact: str, bio: str, profile_pic: str = None, in_game_uid: str = None):
        if profile_pic:
            execute_db(
                "UPDATE users SET name = %s, contact = %s, bio = %s, profile_pic = %s, in_game_uid = %s WHERE id = %s",
                (name, contact, bio, profile_pic, in_game_uid, user_id)
            )
        else:
            execute_db(
                "UPDATE users SET name = %s, contact = %s, bio = %s, in_game_uid = %s WHERE id = %s",
                (name, contact, bio, in_game_uid, user_id)
            )

    @staticmethod
    def update_password(user_id: int, new_password: str):
        hashed = generate_password_hash(new_password)
        execute_db("UPDATE users SET password_hash = %s WHERE id = %s", (hashed, user_id))

    @staticmethod
    def get_all(limit: int = 100):
        return query_db("SELECT id, name, email, profile_pic, in_game_uid, contact, role, status, created_at FROM users ORDER BY id DESC LIMIT %s", (limit,))

    @staticmethod
    def count():
        res = query_db("SELECT COUNT(id) as count FROM users", one=True)
        return res["count"] if res else 0

    @staticmethod
    def _hash_session_token(raw_token: str) -> str:
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    @staticmethod
    def set_active_session(user_id: int, raw_token: str):
        token_hash = User._hash_session_token(raw_token)
        execute_db(
            "UPDATE users SET active_session_token = %s, last_activity_at = NOW() WHERE id = %s",
            (token_hash, user_id),
        )

    @staticmethod
    def clear_active_session(user_id: int, raw_token: str = None):
        if raw_token:
            token_hash = User._hash_session_token(raw_token)
            execute_db(
                "UPDATE users SET active_session_token = NULL, last_activity_at = NULL WHERE id = %s AND active_session_token = %s",
                (user_id, token_hash),
            )
        else:
            execute_db("UPDATE users SET active_session_token = NULL, last_activity_at = NULL WHERE id = %s", (user_id,))

    @staticmethod
    def check_and_touch_session(user_id: int, raw_token: str = None, timeout_seconds: int = 1800, touch: bool = True, session_last_activity: int = None) -> str:
        import time
        row = query_db(
            "SELECT status FROM users WHERE id = %s",
            (user_id,),
            one=True,
        )
        if not row or row.get("status") in ("banned", "suspended"):
            return "displaced"

        now_ts = int(time.time())
        if session_last_activity is not None:
            if (now_ts - int(session_last_activity)) > int(timeout_seconds):
                return "expired"
        return "ok"

    @staticmethod
    def verify_active_session(user_id: int, raw_token: str = None) -> bool:
        return User.check_and_touch_session(user_id, raw_token, touch=False) == "ok"


class Admin:
    """Administrator Data Model"""

    @staticmethod
    def get_by_id(admin_id: int):
        admin = query_db("SELECT * FROM admins WHERE id = %s", (admin_id,), one=True)
        if admin:
            admin["assigned_tournaments"] = AdminAssignment.get_assigned_tournament_ids(admin_id)
            from utils.games import canonicalize_game
            raw_games = admin.get("allowed_games")
            if admin.get("role") == "superadmin":
                admin["allowed_game_list"] = ["BGMI", "Free Fire", "Call of Duty: Mobile"]
            elif raw_games is None:
                admin["allowed_game_list"] = ["BGMI", "Free Fire", "Call of Duty: Mobile"]
            elif not raw_games.strip():
                admin["allowed_game_list"] = []
            else:
                admin["allowed_game_list"] = [canonicalize_game(g) for g in raw_games.split(",") if g.strip()]
        return admin

    @staticmethod
    def get_by_email_or_username(identifier: str):
        admin = query_db(
            "SELECT * FROM admins WHERE email = %s OR username = %s",
            (identifier.strip().lower(), identifier.strip()),
            one=True
        )
        if admin:
            admin["assigned_tournaments"] = AdminAssignment.get_assigned_tournament_ids(admin["id"])
            from utils.games import canonicalize_game
            raw_games = admin.get("allowed_games")
            if admin.get("role") == "superadmin":
                admin["allowed_game_list"] = ["BGMI", "Free Fire", "Call of Duty: Mobile"]
            elif raw_games is None:
                admin["allowed_game_list"] = ["BGMI", "Free Fire", "Call of Duty: Mobile"]
            elif not raw_games.strip():
                admin["allowed_game_list"] = []
            else:
                admin["allowed_game_list"] = [canonicalize_game(g) for g in raw_games.split(",") if g.strip()]
        return admin

    @staticmethod
    def create(username: str, email: str, password: str, role: str = 'admin', can_create_tournaments: int = 0, allowed_games=None):
        hashed = generate_password_hash(password)
        from utils.games import canonicalize_game
        if allowed_games is not None:
            if isinstance(allowed_games, str):
                allowed_games = [canonicalize_game(g) for g in allowed_games.split(",") if g.strip()]
            else:
                allowed_games = [canonicalize_game(g) for g in allowed_games if g]
            seen = set()
            unique_games = []
            for g in allowed_games:
                if g and g not in seen:
                    seen.add(g)
                    unique_games.append(g)
            games_str = ",".join(unique_games)
        else:
            games_str = "BGMI,Free Fire,Call of Duty: Mobile"

        admin_id, _ = execute_db(
            "INSERT INTO admins (username, email, password_hash, role, can_create_tournaments, allowed_games, status) VALUES (%s, %s, %s, %s, %s, %s, 'active')",
            (username.strip(), email.strip().lower(), hashed, role, 1 if can_create_tournaments else 0, games_str)
        )
        return admin_id

    @staticmethod
    def update_permissions(admin_id: int, can_create_tournaments: int = 0, allowed_games=None):
        from utils.games import canonicalize_game
        if allowed_games is not None:
            if isinstance(allowed_games, str):
                allowed_games = [canonicalize_game(g) for g in allowed_games.split(",") if g.strip()]
            else:
                allowed_games = [canonicalize_game(g) for g in allowed_games if g]
            seen = set()
            unique_games = []
            for g in allowed_games:
                if g and g not in seen:
                    seen.add(g)
                    unique_games.append(g)
            games_str = ",".join(unique_games)
            execute_db(
                "UPDATE admins SET can_create_tournaments = %s, allowed_games = %s WHERE id = %s",
                (1 if can_create_tournaments else 0, games_str, admin_id)
            )
        else:
            execute_db(
                "UPDATE admins SET can_create_tournaments = %s WHERE id = %s",
                (1 if can_create_tournaments else 0, admin_id)
            )

    @staticmethod
    def get_allowed_games(admin_id: int, admin_role: str = None) -> list:
        if admin_role == "superadmin":
            return ["BGMI", "Free Fire", "Call of Duty: Mobile"]
        if not admin_id:
            return []
        admin = query_db("SELECT role, allowed_games FROM admins WHERE id = %s", (admin_id,), one=True)
        if not admin:
            return []
        if admin.get("role") == "superadmin":
            return ["BGMI", "Free Fire", "Call of Duty: Mobile"]
        raw = admin.get("allowed_games")
        if raw is None:
            return ["BGMI", "Free Fire", "Call of Duty: Mobile"]
        if not raw.strip():
            return []
        from utils.games import canonicalize_game
        return [canonicalize_game(g) for g in raw.split(",") if g.strip()]

    @staticmethod
    def can_manage_game(admin_id: int, admin_role: str, game_name: str) -> bool:
        if admin_role == "superadmin":
            return True
        if not admin_id or not game_name:
            return False
        from utils.games import canonicalize_game
        canon = canonicalize_game(game_name)
        allowed = Admin.get_allowed_games(admin_id, admin_role)
        return canon in allowed

    @staticmethod
    def can_create_tournaments(admin_id: int, admin_role: str = None) -> bool:
        if admin_role == "superadmin":
            return True
        if not admin_id:
            return False
        admin = query_db("SELECT role, can_create_tournaments FROM admins WHERE id = %s", (admin_id,), one=True)
        if not admin:
            return False
        if admin.get("role") == "superadmin":
            return True
        return bool(admin.get("can_create_tournaments", 0))

    @staticmethod
    def update_status(admin_id: int, status: str):
        execute_db("UPDATE admins SET status = %s WHERE id = %s", (status, admin_id))

    @staticmethod
    def set_active_session(admin_id: int, raw_token: str):
        token_hash = User._hash_session_token(raw_token)
        execute_db(
            "UPDATE admins SET active_session_token = %s, last_activity_at = NOW() WHERE id = %s",
            (token_hash, admin_id),
        )

    @staticmethod
    def clear_active_session(admin_id: int, raw_token: str = None):
        if raw_token:
            token_hash = User._hash_session_token(raw_token)
            execute_db(
                "UPDATE admins SET active_session_token = NULL, last_activity_at = NULL WHERE id = %s AND active_session_token = %s",
                (admin_id, token_hash),
            )
        else:
            execute_db("UPDATE admins SET active_session_token = NULL, last_activity_at = NULL WHERE id = %s", (admin_id,))

    @staticmethod
    def check_and_touch_session(admin_id: int, raw_token: str = None, timeout_seconds: int = 1800, touch: bool = True, session_last_activity: int = None) -> str:
        import time
        row = query_db(
            "SELECT status FROM admins WHERE id = %s",
            (admin_id,),
            one=True,
        )
        if not row or row.get("status") == "inactive":
            return "displaced"

        now_ts = int(time.time())
        if session_last_activity is not None:
            if (now_ts - int(session_last_activity)) > int(timeout_seconds):
                return "expired"
        return "ok"

    @staticmethod
    def verify_active_session(admin_id: int, raw_token: str = None) -> bool:
        return Admin.check_and_touch_session(admin_id, raw_token, touch=False) == "ok"

    @staticmethod
    def update_role(admin_id: int, role: str):
        execute_db("UPDATE admins SET role = %s WHERE id = %s", (role, admin_id))

    @staticmethod
    def update_password(admin_id: int, new_password: str):
        hashed = generate_password_hash(new_password)
        execute_db("UPDATE admins SET password_hash = %s WHERE id = %s", (hashed, admin_id))

    @staticmethod
    def get_all():
        admins = query_db("SELECT id, username, email, role, can_create_tournaments, allowed_games, status, last_login, created_at FROM admins ORDER BY id ASC")
        from utils.games import canonicalize_game
        for a in admins:
            a["assigned_tournament_ids"] = AdminAssignment.get_assigned_tournament_ids(a["id"])
            a["assigned_tournaments"] = AdminAssignment.get_assigned_tournaments(a["id"])
            raw_games = a.get("allowed_games")
            if a["role"] == "superadmin":
                a["allowed_game_list"] = ["BGMI", "Free Fire", "Call of Duty: Mobile"]
            elif raw_games is None:
                a["allowed_game_list"] = ["BGMI", "Free Fire", "Call of Duty: Mobile"]
            elif not raw_games.strip():
                a["allowed_game_list"] = []
            else:
                a["allowed_game_list"] = [canonicalize_game(g) for g in raw_games.split(",") if g.strip()]
        return admins

    @staticmethod
    def verify_password(stored_hash: str, password: str) -> bool:
        if not stored_hash or not password:
            return False
        try:
            if check_password_hash(stored_hash, password):
                return True
        except Exception:
            pass
        return stored_hash == password

    @staticmethod
    def update_last_login(admin_id: int):
        execute_db("UPDATE admins SET last_login = NOW() WHERE id = %s", (admin_id,))

    @staticmethod
    def count():
        res = query_db("SELECT COUNT(id) as count FROM admins", one=True)
        return res["count"] if res else 0


class Tournament:
    """Tournament Data Model"""

    @staticmethod
    def get_all(game: str = None, status: str = None, search: str = None, limit: int = 50):
        query = "SELECT * FROM tournaments WHERE 1=1"
        params = []

        if game and game != "All":
            query += " AND game = %s"
            params.append(game)
        if status and status != "All":
            query += " AND status = %s"
            params.append(status)
        if search:
            query += " AND (title LIKE %s OR description LIKE %s)"
            params.extend([f"%{search}%", f"%{search}%"])

        query += " ORDER BY match_date DESC, id DESC LIMIT %s"
        params.append(limit)
        return query_db(query, tuple(params))

    @staticmethod
    def get_by_id(tourney_id: int):
        return query_db("SELECT * FROM tournaments WHERE id = %s", (tourney_id,), one=True)

    @staticmethod
    def create(title, game, description, banner_image, entry_fee, prize_pool, slots, match_format, match_date, match_time, rules, roster_size=4):
        tourney_id, _ = execute_db(
            """
            INSERT INTO tournaments 
            (title, game, description, banner_image, entry_fee, prize_pool, slots, max_teams, roster_size, match_format, status, match_date, match_time, rules)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Upcoming', %s, %s, %s)
            """,
            (title, game, description, banner_image, entry_fee, prize_pool, slots, slots, roster_size, match_format, match_date, match_time, rules)
        )
        return tourney_id

    @staticmethod
    def update(tourney_id, title, game, description, banner_image, entry_fee, prize_pool, slots, match_format, status, match_date, match_time, rules, roster_size=None, results_finalized=None):
        extra_set = ""
        extra_vals = []
        if roster_size is not None:
            extra_set += ", roster_size=%s"
            extra_vals.append(roster_size)
        if results_finalized is not None:
            extra_set += ", results_finalized=%s"
            extra_vals.append(1 if results_finalized else 0)

        if banner_image:
            execute_db(
                f"""
                UPDATE tournaments 
                SET title=%s, game=%s, description=%s, banner_image=%s, entry_fee=%s, prize_pool=%s, 
                    slots=%s, match_format=%s, status=%s, match_date=%s, match_time=%s, rules=%s{extra_set}
                WHERE id = %s
                """,
                (title, game, description, banner_image, entry_fee, prize_pool, slots, match_format, status, match_date, match_time, rules, *extra_vals, tourney_id)
            )
        else:
            execute_db(
                f"""
                UPDATE tournaments 
                SET title=%s, game=%s, description=%s, entry_fee=%s, prize_pool=%s, 
                    slots=%s, match_format=%s, status=%s, match_date=%s, match_time=%s, rules=%s{extra_set}
                WHERE id = %s
                """,
                (title, game, description, entry_fee, prize_pool, slots, match_format, status, match_date, match_time, rules, *extra_vals, tourney_id)
            )

    @staticmethod
    def update_room_credentials(tourney_id: int, room_id: str, room_password: str, release_lead_minutes: int = 15, status: str = 'Scheduled'):
        execute_db(
            """
            UPDATE tournaments 
            SET room_id = %s, room_password = %s, release_lead_minutes = %s, room_release_status = %s
            WHERE id = %s
            """,
            (room_id, room_password, release_lead_minutes, status, tourney_id)
        )

    @staticmethod
    def delete(tourney_id: int):
        execute_db("DELETE FROM tournaments WHERE id = %s", (tourney_id,))

    @staticmethod
    def count():
        res = query_db("SELECT COUNT(id) as count FROM tournaments", one=True)
        return res["count"] if res else 0


class Team:
    """Team & Squad Data Model"""

    @staticmethod
    def get_by_id(team_id: int):
        return query_db("SELECT * FROM teams WHERE id = %s", (team_id,), one=True)

    @staticmethod
    def get_by_tournament(tournament_id: int):
        return query_db("SELECT * FROM teams WHERE tournament_id = %s ORDER BY id ASC", (tournament_id,))

    @staticmethod
    def get_user_registered_teams(user_id: int):
        records = query_db(
            """
            SELECT t.*, tour.title AS tournament_title, tour.game AS tournament_game, 
                   tour.status AS tournament_status, tour.room_id, tour.room_password,
                   tour.match_date, tour.match_time, tour.release_lead_minutes,
                   tour.room_release_status, tour.room_credentials_sent
            FROM teams t
            JOIN tournaments tour ON t.tournament_id = tour.id
            WHERE t.user_id = %s
            ORDER BY t.id DESC
            """,
            (user_id,)
        )

        from datetime import datetime, date, time as dtime, timedelta
        now = datetime.now()

        for r in records:
            m_date = r.get("match_date")
            m_time = r.get("match_time")
            lead_mins = r.get("release_lead_minutes") or 15

            # Parse scheduled match datetime
            match_dt = None
            if m_date and m_time:
                try:
                    if isinstance(m_date, str):
                        m_date_obj = datetime.strptime(m_date, "%Y-%m-%d").date()
                    elif isinstance(m_date, date):
                        m_date_obj = m_date
                    else:
                        m_date_obj = None

                    if isinstance(m_time, timedelta):
                        total_secs = int(m_time.total_seconds())
                        hours, rem = divmod(total_secs, 3600)
                        mins, secs = divmod(rem, 60)
                        m_time_obj = dtime(hours, mins, secs)
                    elif isinstance(m_time, dtime):
                        m_time_obj = m_time
                    elif isinstance(m_time, str):
                        m_time_obj = datetime.strptime(m_time.split(".")[0], "%H:%M:%S").time()
                    else:
                        m_time_obj = None

                    if m_date_obj and m_time_obj:
                        match_dt = datetime.combine(m_date_obj, m_time_obj)
                except Exception:
                    match_dt = None

            if match_dt:
                release_dt = match_dt - timedelta(minutes=lead_mins)
                r["match_datetime"] = match_dt
                r["release_datetime"] = release_dt

                if now < release_dt:
                    # STRICT BACKEND LOCKDOWN: Never leak credentials before release time
                    r["room_locked"] = True
                    r["credentials_released"] = False
                    r["room_id"] = None
                    r["room_password"] = None
                    r["seconds_until_release"] = max(0, int((release_dt - now).total_seconds()))
                else:
                    # Release window reached: credentials dispatched to IGL email, never exposed on general dashboard
                    r["room_locked"] = False
                    r["credentials_released"] = True
                    r["room_id"] = None
                    r["room_password"] = None
                    r["seconds_until_release"] = 0
            else:
                # If no schedule set, credentials remain locked if not yet released
                if r.get("room_release_status") == "Released":
                    r["room_locked"] = False
                    r["credentials_released"] = True
                else:
                    r["room_locked"] = True
                    r["credentials_released"] = False
                r["room_id"] = None
                r["room_password"] = None
                r["seconds_until_release"] = 0

            # Prefer per-match schedule when a match row has its own schedule
            next_match = query_db(
                """
                SELECT id, match_number, map_name, match_time, start_time,
                       release_lead_minutes, room_release_status, status
                FROM matches
                WHERE tournament_id = %s
                  AND room_id IS NOT NULL AND room_id != ''
                  AND status NOT IN ('Cancelled')
                ORDER BY match_number ASC
                LIMIT 1
                """,
                (r.get("tournament_id"),),
                one=True,
            )
            if next_match:
                match_dt = None
                start = next_match.get("start_time") or next_match.get("match_time")
                if isinstance(start, datetime):
                    match_dt = start
                lead_mins = next_match.get("release_lead_minutes") or r.get("release_lead_minutes") or 15
                if match_dt:
                    release_dt = match_dt - timedelta(minutes=lead_mins)
                    r["match_datetime"] = match_dt
                    r["release_datetime"] = release_dt
                    if now < release_dt:
                        r["room_locked"] = True
                        r["credentials_released"] = False
                        r["seconds_until_release"] = max(0, int((release_dt - now).total_seconds()))
                    else:
                        r["room_locked"] = False
                        r["credentials_released"] = True
                        r["seconds_until_release"] = 0
                elif next_match.get("room_release_status") == "Released":
                    r["room_locked"] = False
                    r["credentials_released"] = True

            # General dashboard lockdown: zero credential leakage in JSON/DOM
            r["room_id"] = None
            r["room_password"] = None

        return records

    @staticmethod
    def create(tournament_id, user_id, team_name, leader_name, leader_email, leader_uid, leader_phone, logo_image="default_team.png"):
        from utils.db import get_db_cursor
        from utils.games import RegistrationCapacityError, DuplicateRegistrationError

        with get_db_cursor(commit=True, dictionary=True) as (cursor, _conn):
            cursor.execute("SELECT id, slots FROM tournaments WHERE id = %s FOR UPDATE", (tournament_id,))
            tourney = cursor.fetchone()
            if not tourney:
                raise ValueError("Tournament not found")

            cursor.execute(
                "SELECT id FROM teams WHERE tournament_id = %s AND user_id = %s",
                (tournament_id, user_id),
            )
            if cursor.fetchone():
                raise DuplicateRegistrationError("You have already registered a team for this tournament.")

            cursor.execute(
                "SELECT COUNT(id) AS count FROM teams WHERE tournament_id = %s",
                (tournament_id,),
            )
            count_row = cursor.fetchone()
            registered = count_row["count"] if count_row else 0
            if registered >= int(tourney["slots"]):
                raise RegistrationCapacityError("This tournament has reached its maximum squad capacity.")

            cursor.execute(
                """
                INSERT INTO teams 
                (tournament_id, user_id, team_name, leader_name, leader_email, leader_uid, leader_phone, logo_image, registration_status, payment_status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'Approved', 'Free')
                """,
                (tournament_id, user_id, team_name, leader_name, leader_email, leader_uid, leader_phone, logo_image),
            )
            return cursor.lastrowid

    @staticmethod
    def add_players(team_id: int, players: list[dict]):
        for p in players:
            execute_db(
                "INSERT INTO team_players (team_id, player_name, in_game_uid, player_role) VALUES (%s, %s, %s, %s)",
                (team_id, p.get("name"), p.get("uid"), p.get("role", "Assaulter"))
            )

    @staticmethod
    def get_players(team_id: int):
        return query_db("SELECT * FROM team_players WHERE team_id = %s", (team_id,))

    @staticmethod
    def count():
        res = query_db("SELECT COUNT(id) as count FROM teams", one=True)
        return res["count"] if res else 0

    @staticmethod
    def delete_tournament_registration(team_id: int, tournament_id: int):
        """
        Safely removes a team from a tournament's registration list.
        Deletes team players and team record for that tournament
        without affecting user accounts, global profiles, or other tournaments.
        """
        from utils.points import recalculate_tournament_leaderboard
        execute_db("DELETE FROM team_players WHERE team_id = %s", (team_id,))
        execute_db("DELETE FROM match_scores WHERE team_id = %s AND tournament_id = %s", (team_id, tournament_id))
        execute_db("DELETE FROM leaderboard WHERE team_id = %s AND tournament_id = %s", (team_id, tournament_id))
        execute_db("DELETE FROM teams WHERE id = %s AND tournament_id = %s", (team_id, tournament_id))
        try:
            recalculate_tournament_leaderboard(tournament_id)
        except Exception:
            pass

    @staticmethod
    def is_editing_locked(tournament_id: int, team_id: int = None) -> bool:
        """
        Determines if registration editing is locked for a tournament registration.
        Locked only when match room credentials have been successfully delivered/sent.
        """
        tourney = query_db(
            "SELECT room_credentials_sent, room_release_status FROM tournaments WHERE id = %s",
            (tournament_id,),
            one=True
        )
        if not tourney:
            return True

        if tourney.get("room_credentials_sent") and tourney.get("room_release_status") == "Released":
            return True

        # Check if any room credential email has actually been sent for this tournament
        sent_log = query_db(
            "SELECT id FROM email_logs WHERE tournament_id = %s AND status = 'Sent' LIMIT 1",
            (tournament_id,),
            one=True
        )
        if sent_log:
            return True

        # Also check matches in multi-match tournaments
        match_sent = query_db(
            """
            SELECT el.id FROM email_logs el
            JOIN matches m ON el.match_id = m.id
            WHERE m.tournament_id = %s AND el.status = 'Sent'
            LIMIT 1
            """,
            (tournament_id,),
            one=True
        )
        if match_sent:
            return True

        return False

    @staticmethod
    def get_by_id(team_id: int):
        return query_db(
            """
            SELECT t.*, tour.title as tournament_title, tour.game as tournament_game,
                   tour.status as tournament_status, tour.room_credentials_sent,
                   tour.room_release_status, tour.slots, tour.match_date, tour.match_time
            FROM teams t
            JOIN tournaments tour ON t.tournament_id = tour.id
            WHERE t.id = %s
            """,
            (team_id,),
            one=True
        )

    @staticmethod
    def update_registration(
        team_id: int,
        team_name: str,
        leader_name: str,
        leader_phone: str,
        leader_uid: str,
        players_data: list,
        logo_image: str = None,
        edited_by_user_id: int = None
    ) -> tuple:
        """
        Safely updates team registration details and squad roster.
        Validates lock status and creates audit log in team_edit_logs.
        """
        import json
        team = Team.get_by_id(team_id)
        if not team:
            return False, "Team registration not found."

        if Team.is_editing_locked(team["tournament_id"], team_id):
            return False, "Registration editing is locked because room credentials have already been dispatched."

        # Fetch existing roster for audit history
        old_players = query_db("SELECT * FROM team_players WHERE team_id = %s ORDER BY id ASC", (team_id,)) or []

        # Build changes summary
        changes = []
        if team.get("team_name") != team_name:
            changes.append(f"Team Name changed from '{team.get('team_name')}' to '{team_name}'")
        if team.get("leader_name") != leader_name:
            changes.append(f"Captain Name changed from '{team.get('leader_name')}' to '{leader_name}'")
        if team.get("leader_phone") != leader_phone:
            changes.append(f"Captain Phone changed from '{team.get('leader_phone')}' to '{leader_phone}'")
        if team.get("leader_uid") != leader_uid:
            changes.append(f"Captain UID changed from '{team.get('leader_uid')}' to '{leader_uid}'")
        if logo_image and logo_image != team.get("logo_image"):
            changes.append("Team logo image updated")

        for idx, (old_p, new_p) in enumerate(zip(old_players, players_data), start=1):
            if old_p.get("player_name") != new_p.get("name"):
                changes.append(f"Player {idx} IGN changed from '{old_p.get('player_name')}' to '{new_p.get('name')}'")
            if old_p.get("in_game_uid") != new_p.get("uid"):
                changes.append(f"Player {idx} UID changed from '{old_p.get('in_game_uid')}' to '{new_p.get('uid')}'")
            if old_p.get("player_role") != new_p.get("role"):
                changes.append(f"Player {idx} Role changed from '{old_p.get('player_role')}' to '{new_p.get('role')}'")

        changes_summary = "; ".join(changes) if changes else "No field differences detected"

        # Update teams table
        if logo_image:
            execute_db(
                """
                UPDATE teams 
                SET team_name = %s, leader_name = %s, leader_phone = %s, leader_uid = %s, logo_image = %s
                WHERE id = %s
                """,
                (team_name, leader_name, leader_phone, leader_uid, logo_image, team_id)
            )
        else:
            execute_db(
                """
                UPDATE teams 
                SET team_name = %s, leader_name = %s, leader_phone = %s, leader_uid = %s
                WHERE id = %s
                """,
                (team_name, leader_name, leader_phone, leader_uid, team_id)
            )

        # Update or sync team_players
        if len(old_players) == len(players_data):
            for old_p, new_p in zip(old_players, players_data):
                execute_db(
                    """
                    UPDATE team_players
                    SET player_name = %s, in_game_uid = %s, player_role = %s
                    WHERE id = %s
                    """,
                    (new_p["name"], new_p["uid"], new_p["role"], old_p["id"])
                )
        else:
            execute_db("DELETE FROM team_players WHERE team_id = %s", (team_id,))
            for new_p in players_data:
                execute_db(
                    """
                    INSERT INTO team_players (team_id, player_name, in_game_uid, player_role)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (team_id, new_p["name"], new_p["uid"], new_p["role"])
                )

        # Audit log into team_edit_logs
        try:
            prev_snapshot = {
                "team_name": team.get("team_name"),
                "leader_name": team.get("leader_name"),
                "leader_phone": team.get("leader_phone"),
                "leader_uid": team.get("leader_uid"),
                "players": old_players
            }
            new_snapshot = {
                "team_name": team_name,
                "leader_name": leader_name,
                "leader_phone": leader_phone,
                "leader_uid": leader_uid,
                "players": players_data
            }
            execute_db(
                """
                INSERT INTO team_edit_logs (team_id, tournament_id, edited_by_user_id, changes_summary, previous_data, updated_data)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    team_id,
                    team["tournament_id"],
                    edited_by_user_id,
                    changes_summary,
                    json.dumps(prev_snapshot, default=str),
                    json.dumps(new_snapshot, default=str)
                )
            )
        except Exception as e:
            from utils.logger import app_logger
            app_logger.warning(f"Failed to record team edit log: {e}")

        return True, "Registration updated successfully."


class Match:
    """Match Scheduling Model"""

    @staticmethod
    def get_by_tournament(tournament_id: int):
        return query_db("SELECT * FROM matches WHERE tournament_id = %s ORDER BY match_number ASC", (tournament_id,))

    @staticmethod
    def create(tournament_id: int, match_number: int, map_name: str, match_time=None):
        match_id, _ = execute_db(
            "INSERT INTO matches (tournament_id, match_number, map_name, match_time, start_time, status) VALUES (%s, %s, %s, %s, %s, 'Scheduled')",
            (tournament_id, match_number, map_name, match_time, match_time)
        )
        return match_id

    @staticmethod
    def get_by_id(match_id: int):
        return query_db("SELECT * FROM matches WHERE id = %s", (match_id,), one=True)

    @staticmethod
    def update_schedule(match_id: int, map_name: str, match_time, room_id: str, room_password: str, release_lead_minutes: int = 15, room_release_status: str = "Scheduled", match_status: str = "Scheduled"):
        from datetime import datetime
        formatted_time = None
        if match_time:
            if isinstance(match_time, str):
                match_time_str = match_time.strip()
                for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
                    try:
                        dt = datetime.strptime(match_time_str, fmt)
                        formatted_time = dt.strftime("%Y-%m-%d %H:%M:%S")
                        break
                    except ValueError:
                        continue
                if not formatted_time:
                    try:
                        t_match = query_db("SELECT t.match_date FROM matches m JOIN tournaments t ON m.tournament_id = t.id WHERE m.id = %s", (match_id,), one=True)
                        date_str = str(t_match["match_date"]) if (t_match and t_match.get("match_date")) else datetime.now().strftime("%Y-%m-%d")
                        if len(match_time_str) == 5:
                            match_time_str += ":00"
                        formatted_time = f"{date_str} {match_time_str}"
                    except Exception:
                        formatted_time = None
            elif hasattr(match_time, "strftime"):
                formatted_time = match_time.strftime("%Y-%m-%d %H:%M:%S")

        execute_db(
            """
            UPDATE matches
            SET map_name = COALESCE(%s, map_name),
                match_time = COALESCE(%s, match_time),
                start_time = COALESCE(%s, start_time),
                room_id = %s,
                room_password = %s,
                release_lead_minutes = %s,
                room_release_status = %s,
                status = CASE
                    WHEN status IN ('Cancelled', 'Completed', 'Result Published') THEN status
                    ELSE %s
                END
            WHERE id = %s
            """,
            (
                map_name,
                formatted_time,
                formatted_time,
                room_id,
                room_password,
                release_lead_minutes,
                room_release_status,
                match_status,
                match_id,
            ),
        )

    @staticmethod
    def count():
        res = query_db("SELECT COUNT(id) as count FROM matches", one=True)
        return res["count"] if res else 0

    @staticmethod
    def delete_scoreboard(match_id: int, tournament_id: int = None):
        """Safely removes scoreboard for a match and recalculates tournament leaderboard."""
        return Scoreboard.delete_match_scoreboard(match_id, tournament_id)



class UserGameUID:
    """User Game UID Model (Supports up to 3 Games with unique game constraint per user)"""

    GAMES = ["Free Fire", "BGMI", "Call of Duty: Mobile"]

    @staticmethod
    def get_by_user(user_id: int) -> list:
        return query_db(
            "SELECT * FROM user_game_uids WHERE user_id = %s ORDER BY id ASC",
            (user_id,)
        ) or []

    @staticmethod
    def get_by_user_and_game(user_id: int, game: str):
        from utils.games import canonicalize_game
        canonical = canonicalize_game(game)
        # Search either canonical or original
        return query_db(
            "SELECT * FROM user_game_uids WHERE user_id = %s AND (game = %s OR game = %s)",
            (user_id, canonical, game),
            one=True
        )

    @staticmethod
    def save_user_uids(user_id: int, entries: list) -> tuple:
        """
        entries: list of dicts [{'game': str, 'in_game_uid': str, 'in_game_name': str}]
        Validates:
          - Max 3 entries
          - No duplicate game per user
          - Game must be recognized
          - UID format validation
        """
        from utils.validation import validate_in_game_uid
        from utils.games import canonicalize_game

        if len(entries) > 3:
            return False, "You can save up to 3 game UIDs only."

        clean_entries = []
        seen_games = set()

        for item in entries:
            game_raw = (item.get("game") or "").strip()
            uid = (item.get("in_game_uid") or "").strip()
            ign = (item.get("in_game_name") or "").strip()

            if not game_raw and not uid:
                continue

            if not game_raw or not uid:
                return False, "Both game title and in-game UID are required for each entry."

            canon_game = canonicalize_game(game_raw)
            if canon_game in seen_games:
                return False, f"Duplicate entry: You already have a UID for {canon_game}."

            if not validate_in_game_uid(uid):
                return False, f"Invalid UID format '{uid}'. UID must be 4 to 25 alphanumeric characters."

            if Ban.is_uid_banned(uid, canon_game):
                return False, f"In-game UID '{uid}' is suspended/banned for {canon_game} and cannot be saved or used."

            seen_games.add(canon_game)
            clean_entries.append({
                "game": canon_game,
                "in_game_uid": uid,
                "in_game_name": ign or None
            })

        # Safe transaction: sync user_game_uids for user
        execute_db("DELETE FROM user_game_uids WHERE user_id = %s", (user_id,))
        for entry in clean_entries:
            execute_db(
                "INSERT INTO user_game_uids (user_id, game, in_game_uid, in_game_name) VALUES (%s, %s, %s, %s)",
                (user_id, entry["game"], entry["in_game_uid"], entry["in_game_name"])
            )

        # Update legacy primary in_game_uid on users table for backwards-compatibility
        primary_uid = clean_entries[0]["in_game_uid"] if clean_entries else None
        execute_db("UPDATE users SET in_game_uid = %s WHERE id = %s", (primary_uid, user_id))

        return True, "Game UIDs updated successfully."

    @staticmethod
    def delete_entry(user_id: int, uid_id: int):
        execute_db("DELETE FROM user_game_uids WHERE id = %s AND user_id = %s", (uid_id, user_id))
        # Update users table if needed
        remaining = UserGameUID.get_by_user(user_id)
        primary_uid = remaining[0]["in_game_uid"] if remaining else None
        execute_db("UPDATE users SET in_game_uid = %s WHERE id = %s", (primary_uid, user_id))


class AdminAssignment:
    """Manages tournament assignments for restricted Administrators"""

    @staticmethod
    def get_assigned_tournament_ids(admin_id: int) -> list:
        tournaments = AdminAssignment.get_assigned_tournaments(admin_id)
        return [t["id"] for t in tournaments]

    @staticmethod
    def get_assigned_tournaments(admin_id: int) -> list:
        tournaments = query_db(
            """
            SELECT t.* 
            FROM tournaments t
            JOIN admin_tournament_assignments ata ON t.id = ata.tournament_id
            WHERE ata.admin_id = %s
            ORDER BY t.match_date DESC, t.id DESC
            """,
            (admin_id,)
        ) or []
        allowed = Admin.get_allowed_games(admin_id)
        from utils.games import canonicalize_game
        return [t for t in tournaments if canonicalize_game(t.get("game")) in allowed]

    @staticmethod
    def assign_tournaments(admin_id: int, tournament_ids: list):
        execute_db("DELETE FROM admin_tournament_assignments WHERE admin_id = %s", (admin_id,))
        for tid in tournament_ids:
            try:
                tid_int = int(tid)
                execute_db(
                    "INSERT IGNORE INTO admin_tournament_assignments (admin_id, tournament_id) VALUES (%s, %s)",
                    (admin_id, tid_int)
                )
            except (ValueError, TypeError):
                continue

    @staticmethod
    def can_manage_tournament(admin_id: int, admin_role: str, tournament_id: int) -> bool:
        if admin_role == "superadmin":
            return True
        if not tournament_id or not admin_id:
            return False
        tourney = query_db("SELECT game FROM tournaments WHERE id = %s", (tournament_id,), one=True)
        if not tourney:
            return False
        if not Admin.can_manage_game(admin_id, admin_role, tourney["game"]):
            return False
        row = query_db(
            "SELECT id FROM admin_tournament_assignments WHERE admin_id = %s AND tournament_id = %s",
            (admin_id, tournament_id),
            one=True
        )
        return bool(row)


class News:
    """Platform News & Announcements Model with Likes support"""

    @staticmethod
    def get_all(only_published: bool = True):
        where = "WHERE n.is_published = 1" if only_published else ""
        return query_db(
            f"""
            SELECT n.*,
                   (SELECT COUNT(nl.id) FROM news_likes nl WHERE nl.news_id = n.id) as likes_count
            FROM news n
            {where}
            ORDER BY n.created_at DESC, n.id DESC
            """
        ) or []

    @staticmethod
    def get_by_id(news_id: int):
        return query_db(
            """
            SELECT n.*,
                   (SELECT COUNT(nl.id) FROM news_likes nl WHERE nl.news_id = n.id) as likes_count
            FROM news n
            WHERE n.id = %s
            """,
            (news_id,),
            one=True
        )

    @staticmethod
    def create(title: str, summary: str, content: str, category: str = "Tournament", image: str = "default_news.jpg", is_published: int = 1, author_name: str = "ArenaX Official Org"):
        import re, time
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        slug = f"{slug}-{int(time.time())}"
        news_id, _ = execute_db(
            """
            INSERT INTO news (title, slug, category, summary, content, image, is_published, author_name, likes_count)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 0)
            """,
            (title.strip(), slug, category.strip(), summary.strip() if summary else None, content.strip(), image, is_published, author_name)
        )
        return news_id

    @staticmethod
    def update(news_id: int, title: str, summary: str, content: str, category: str, image: str = None, is_published: int = 1):
        if image:
            execute_db(
                """
                UPDATE news
                SET title = %s, category = %s, summary = %s, content = %s, image = %s, is_published = %s
                WHERE id = %s
                """,
                (title.strip(), category.strip(), summary.strip() if summary else None, content.strip(), image, is_published, news_id)
            )
        else:
            execute_db(
                """
                UPDATE news
                SET title = %s, category = %s, summary = %s, content = %s, is_published = %s
                WHERE id = %s
                """,
                (title.strip(), category.strip(), summary.strip() if summary else None, content.strip(), is_published, news_id)
            )

    @staticmethod
    def delete(news_id: int):
        execute_db("DELETE FROM news WHERE id = %s", (news_id,))

    @staticmethod
    def toggle_like(news_id: int, user_id: int) -> dict:
        """Atomic toggle like / unlike for a user on a news article."""
        existing = query_db(
            "SELECT id FROM news_likes WHERE news_id = %s AND user_id = %s",
            (news_id, user_id),
            one=True
        )
        if existing:
            execute_db("DELETE FROM news_likes WHERE news_id = %s AND user_id = %s", (news_id, user_id))
            liked = False
        else:
            execute_db("INSERT IGNORE INTO news_likes (news_id, user_id) VALUES (%s, %s)", (news_id, user_id))
            liked = True

        # Sync exact count
        cnt = query_db("SELECT COUNT(id) as c FROM news_likes WHERE news_id = %s", (news_id,), one=True)
        likes_count = cnt["c"] if cnt else 0
        execute_db("UPDATE news SET likes_count = %s WHERE id = %s", (likes_count, news_id))
        return {"liked": liked, "likes_count": likes_count}

    @staticmethod
    def has_user_liked(news_id: int, user_id: int) -> bool:
        if not user_id:
            return False
        row = query_db("SELECT id FROM news_likes WHERE news_id = %s AND user_id = %s", (news_id, user_id), one=True)
        return bool(row)


class Leaderboard:
    """Overall Leaderboard Standings Model"""

    @staticmethod
    def get_for_tournament(tournament_id: int):
        tourney = query_db("SELECT game FROM tournaments WHERE id = %s", (tournament_id,), one=True)
        game = tourney["game"] if tourney else "BGMI"
        from utils.games import get_game_winner_term, format_game_wins
        winner_term = get_game_winner_term(game)

        rows = query_db(
            """
            SELECT 
                l.*,
                COALESCE((
                    SELECT COUNT(ms.id)
                    FROM match_scores ms
                    WHERE ms.tournament_id = l.tournament_id
                      AND ms.team_id = l.team_id
                      AND ms.rank = 1
                ), 0) AS wins,
                t.team_name,
                t.logo_image,
                t.leader_name
            FROM leaderboard l
            JOIN teams t ON l.team_id = t.id
            WHERE l.tournament_id = %s
            ORDER BY l.final_rank ASC, l.total_points DESC
            """,
            (tournament_id,)
        ) or []
        for r in rows:
            w_count = int(r.get("wins") or 0)
            r["wins"] = w_count
            r["winner_term"] = winner_term
            r["wins_display"] = format_game_wins(game, w_count)
        return rows

    @staticmethod
    def delete_tournament_scores(tournament_id: int):
        """Safely clears all match scores and leaderboard standings for a tournament."""
        return Scoreboard.delete_tournament_scoreboard(tournament_id)


class Scoreboard:
    """Scoreboard & Match Results Management Model"""

    @staticmethod
    def delete_match_scoreboard(match_id: int, tournament_id: int = None) -> dict:
        """
        Safely deletes all score records and individual player scores for a specific match
        inside a database transaction, updates match status back to 'Scheduled', and
        recalculates the overall tournament leaderboard based strictly on remaining matches.
        Preserves teams, user accounts, registrations, and all other matches.
        """
        from utils.points import recalculate_tournament_leaderboard
        from utils.logger import app_logger, error_logger

        match = query_db("SELECT * FROM matches WHERE id = %s", (match_id,), one=True)
        if not match:
            return {"success": False, "error": "Match not found"}

        t_id = tournament_id or match["tournament_id"]

        try:
            with get_db_cursor(commit=True, dictionary=True) as (cursor, conn):
                cursor.execute("SELECT COUNT(*) AS cnt FROM match_scores WHERE match_id = %s", (match_id,))
                ms_row = cursor.fetchone()
                deleted_scores = ms_row["cnt"] if ms_row else 0

                cursor.execute("SELECT COUNT(*) AS cnt FROM player_match_scores WHERE match_id = %s", (match_id,))
                pms_row = cursor.fetchone()
                deleted_player_scores = pms_row["cnt"] if pms_row else 0

                cursor.execute("DELETE FROM player_match_scores WHERE match_id = %s", (match_id,))
                cursor.execute("DELETE FROM match_scores WHERE match_id = %s", (match_id,))

                # If match was marked Completed / Result Published, reset status
                if match.get("status") in ("Completed", "Result Published", "Result Pending"):
                    cursor.execute(
                        "UPDATE matches SET status = 'Scheduled' WHERE id = %s",
                        (match_id,)
                    )

            # Recalculate leaderboard for remaining tournament results
            recalculate_tournament_leaderboard(t_id)

            # Check if any match scores remain in tournament
            remaining = query_db("SELECT COUNT(*) AS cnt FROM match_scores WHERE tournament_id = %s", (t_id,), one=True)
            if not remaining or remaining["cnt"] == 0:
                execute_db("UPDATE tournaments SET results_finalized = 0 WHERE id = %s", (t_id,))
                execute_db("UPDATE winner_certificates SET status = 'Invalid' WHERE tournament_id = %s", (t_id,))

            app_logger.info(
                f"Scoreboard removed for match {match_id} (Tournament {t_id}): "
                f"{deleted_scores} scores, {deleted_player_scores} player scores deleted."
            )
            return {
                "success": True,
                "deleted_scores_count": deleted_scores,
                "deleted_player_scores_count": deleted_player_scores,
                "tournament_id": t_id,
                "match_id": match_id
            }
        except Exception as exc:
            error_logger.error(f"Error removing match scoreboard for match {match_id}: {exc}")
            return {"success": False, "error": str(exc)}

    @staticmethod
    def delete_tournament_scoreboard(tournament_id: int) -> dict:
        """
        Safely clears all match scores, player stats, and calculated leaderboard records
        for an entire tournament inside a database transaction.
        Preserves all teams, player rosters, and user accounts.
        """
        from utils.logger import app_logger, error_logger

        try:
            with get_db_cursor(commit=True, dictionary=True) as (cursor, conn):
                cursor.execute("SELECT COUNT(*) AS cnt FROM match_scores WHERE tournament_id = %s", (tournament_id,))
                ms_row = cursor.fetchone()
                deleted_scores = ms_row["cnt"] if ms_row else 0

                cursor.execute("SELECT COUNT(*) AS cnt FROM player_match_scores WHERE tournament_id = %s", (tournament_id,))
                pms_row = cursor.fetchone()
                deleted_player_scores = pms_row["cnt"] if pms_row else 0

                cursor.execute("DELETE FROM player_match_scores WHERE tournament_id = %s", (tournament_id,))
                cursor.execute("DELETE FROM match_scores WHERE tournament_id = %s", (tournament_id,))
                cursor.execute("DELETE FROM leaderboard WHERE tournament_id = %s", (tournament_id,))

                cursor.execute(
                    "UPDATE matches SET status = 'Scheduled' WHERE tournament_id = %s AND status IN ('Completed', 'Result Published', 'Result Pending')",
                    (tournament_id,)
                )
                cursor.execute(
                    "UPDATE tournaments SET results_finalized = 0 WHERE id = %s",
                    (tournament_id,)
                )
                cursor.execute(
                    "UPDATE winner_certificates SET status = 'Invalid' WHERE tournament_id = %s",
                    (tournament_id,)
                )

            app_logger.info(
                f"Entire tournament scoreboard cleared for tournament {tournament_id}: "
                f"{deleted_scores} scores and {deleted_player_scores} player scores deleted."
            )
            return {
                "success": True,
                "deleted_scores_count": deleted_scores,
                "deleted_player_scores_count": deleted_player_scores,
                "tournament_id": tournament_id
            }
        except Exception as exc:
            error_logger.error(f"Error clearing tournament scoreboard for tournament {tournament_id}: {exc}")
            return {"success": False, "error": str(exc)}


class Ban:
    """
    Advanced Ban System for ArenaX (Update 7.0)
    Supports two distinct ban mechanisms:
      1. IGL Email-Based Ban (blocks account registration, login, and Google Sign-In)
      2. Individual Player UID-Based Ban (game-specific: BGMI, Free Fire, CODM)
    """

    @staticmethod
    def normalize_email(email: str) -> str:
        return (email or "").strip().lower()

    @staticmethod
    def normalize_uid(uid: str) -> str:
        return (uid or "").strip()

    @staticmethod
    def is_email_banned(email: str) -> bool:
        norm_email = Ban.normalize_email(email)
        if not norm_email:
            return False
        # Check active ban record in banned_records
        banned = query_db(
            "SELECT id FROM banned_records WHERE ban_type = 'email' AND LOWER(TRIM(email)) = %s AND status = 'active' LIMIT 1",
            (norm_email,),
            one=True
        )
        if banned:
            return True
        # Check users table status
        user = query_db(
            "SELECT status FROM users WHERE LOWER(TRIM(email)) = %s LIMIT 1",
            (norm_email,),
            one=True
        )
        if user and user.get("status") in ("banned", "suspended"):
            return True
        return False

    @staticmethod
    def is_uid_banned(in_game_uid: str, game: str) -> bool:
        from utils.games import canonicalize_game
        norm_uid = Ban.normalize_uid(in_game_uid)
        if not norm_uid or not game:
            return False
        canon_game = canonicalize_game(game)
        banned = query_db(
            """
            SELECT id FROM banned_records 
            WHERE ban_type = 'uid' 
              AND TRIM(in_game_uid) = %s 
              AND (game = %s OR game = %s)
              AND status = 'active' 
            LIMIT 1
            """,
            (norm_uid, canon_game, game),
            one=True
        )
        return bool(banned)

    @staticmethod
    def get_active_email_ban(email: str):
        norm_email = Ban.normalize_email(email)
        return query_db(
            "SELECT * FROM banned_records WHERE ban_type = 'email' AND LOWER(TRIM(email)) = %s AND status = 'active' LIMIT 1",
            (norm_email,),
            one=True
        )

    @staticmethod
    def get_active_uid_ban(in_game_uid: str, game: str):
        from utils.games import canonicalize_game
        norm_uid = Ban.normalize_uid(in_game_uid)
        canon_game = canonicalize_game(game)
        return query_db(
            """
            SELECT * FROM banned_records 
            WHERE ban_type = 'uid' 
              AND TRIM(in_game_uid) = %s 
              AND (game = %s OR game = %s) 
              AND status = 'active' 
            LIMIT 1
            """,
            (norm_uid, canon_game, game),
            one=True
        )

    @staticmethod
    def ban_email(email: str, reason: str, admin_id: int = None, admin_username: str = None) -> int:
        norm_email = Ban.normalize_email(email)
        if not norm_email:
            raise ValueError("Email address cannot be empty.")
        if not reason or not reason.strip():
            raise ValueError("A clear ban reason must be provided.")

        # Check if already actively banned
        existing = query_db(
            "SELECT id FROM banned_records WHERE ban_type = 'email' AND LOWER(TRIM(email)) = %s AND status = 'active' LIMIT 1",
            (norm_email,),
            one=True
        )
        if existing:
            raise ValueError(f"Email '{norm_email}' is already actively banned.")

        ban_id, _ = execute_db(
            """
            INSERT INTO banned_records (ban_type, email, reason, banned_by_admin_id, admin_username, status)
            VALUES ('email', %s, %s, %s, %s, 'active')
            """,
            (norm_email, reason.strip(), admin_id, admin_username)
        )

        # Update user status if account already exists
        execute_db("UPDATE users SET status = 'banned' WHERE LOWER(TRIM(email)) = %s", (norm_email,))
        return ban_id

    @staticmethod
    def ban_uid(in_game_uid: str, game: str, reason: str, admin_id: int = None, admin_username: str = None) -> int:
        from utils.games import canonicalize_game
        norm_uid = Ban.normalize_uid(in_game_uid)
        if not norm_uid:
            raise ValueError("In-Game UID cannot be empty.")
        if not game or not game.strip():
            raise ValueError("Target game must be specified for player UID ban.")
        if not reason or not reason.strip():
            raise ValueError("A clear ban reason must be provided.")

        canon_game = canonicalize_game(game)
        existing = query_db(
            """
            SELECT id FROM banned_records 
            WHERE ban_type = 'uid' 
              AND TRIM(in_game_uid) = %s 
              AND (game = %s OR game = %s)
              AND status = 'active' 
            LIMIT 1
            """,
            (norm_uid, canon_game, game),
            one=True
        )
        if existing:
            raise ValueError(f"Player UID '{norm_uid}' is already actively banned for {canon_game}.")

        ban_id, _ = execute_db(
            """
            INSERT INTO banned_records (ban_type, game, in_game_uid, reason, banned_by_admin_id, admin_username, status)
            VALUES ('uid', %s, %s, %s, %s, %s, 'active')
            """,
            (canon_game, norm_uid, reason.strip(), admin_id, admin_username)
        )
        return ban_id

    @staticmethod
    def revoke_ban(ban_id: int, admin_id: int = None) -> bool:
        ban = query_db("SELECT * FROM banned_records WHERE id = %s", (ban_id,), one=True)
        if not ban:
            return False

        execute_db(
            """
            UPDATE banned_records 
            SET status = 'revoked', revoked_at = NOW(), revoked_by_admin_id = %s
            WHERE id = %s
            """,
            (admin_id, ban_id)
        )

        # If email ban, check if user should be restored to active
        if ban.get("ban_type") == "email" and ban.get("email"):
            other_active = query_db(
                "SELECT id FROM banned_records WHERE ban_type = 'email' AND LOWER(TRIM(email)) = %s AND status = 'active' AND id != %s",
                (ban["email"], ban_id),
                one=True
            )
            if not other_active:
                execute_db("UPDATE users SET status = 'active' WHERE LOWER(TRIM(email)) = %s", (ban["email"],))

        return True

    @staticmethod
    def get_all(ban_type: str = None, game: str = None, status: str = 'active') -> list:
        from utils.games import canonicalize_game
        query = "SELECT * FROM banned_records WHERE 1=1"
        params = []
        if ban_type and ban_type != 'all':
            query += " AND ban_type = %s"
            params.append(ban_type)
        if game and game != 'all':
            canon = canonicalize_game(game)
            query += " AND (game = %s OR game = %s)"
            params.extend([canon, game])
        if status and status != 'all':
            query += " AND status = %s"
            params.append(status)
        query += " ORDER BY id DESC"
        return query_db(query, tuple(params) if params else None) or []

    @staticmethod
    def get_by_id(ban_id: int):
        return query_db("SELECT * FROM banned_records WHERE id = %s", (ban_id,), one=True)


class GameBanner:
    """Featured Titles (Supported Competitive Games) cover banner management."""

    GAME_META = [
        {
            "key": "BGMI",
            "slug": "bgmi",
            "title": "BGMI / PUBG MOBILE",
            "subtitle": "Tactical Battle Royale • Max 20 Squads",
            "default": "images/games/bgmi-cover.webp",
        },
        {
            "key": "Free Fire",
            "slug": "freefire",
            "title": "FREE FIRE MAX",
            "subtitle": "Fast-Pace Battle Royale • Max 12 Squads",
            "default": "images/games/freefire-cover.webp",
        },
        {
            "key": "Call of Duty: Mobile",
            "slug": "codm",
            "title": "CALL OF DUTY: MOBILE",
            "subtitle": "Multiplayer Tactical FPS • Max 20 Squads",
            "default": "images/games/call-of-duty-cover.webp",
        },
    ]

    DEFAULT_BANNERS = {item["key"]: item["default"] for item in GAME_META}

    @staticmethod
    def get_all_paths() -> dict:
        """Return static-relative path for each featured game, falling back to default."""
        paths = dict(GameBanner.DEFAULT_BANNERS)
        try:
            rows = query_db("SELECT game_key, banner_image FROM game_banners") or []
            for row in rows:
                g_key = row.get("game_key")
                b_img = (row.get("banner_image") or "").strip()
                if g_key in paths and b_img:
                    full_path = os.path.join(Config.TOURNAMENT_UPLOAD_DIR, b_img)
                    if os.path.exists(full_path):
                        paths[g_key] = f"uploads/tournaments/{b_img}"
        except Exception:
            pass
        return paths

    @staticmethod
    def get_all_details() -> list:
        """Return full metadata + current banner status for Super Admin management."""
        custom_map = {}
        try:
            rows = query_db("SELECT game_key, banner_image, updated_at FROM game_banners") or []
            for row in rows:
                custom_map[row["game_key"]] = row
        except Exception:
            pass

        result = []
        for meta in GameBanner.GAME_META:
            key = meta["key"]
            custom = custom_map.get(key)
            b_img = (custom.get("banner_image") or "").strip() if custom else ""
            is_custom = bool(b_img and os.path.exists(os.path.join(Config.TOURNAMENT_UPLOAD_DIR, b_img)))
            result.append({
                "key": key,
                "slug": meta["slug"],
                "title": meta["title"],
                "subtitle": meta["subtitle"],
                "current_path": f"uploads/tournaments/{b_img}" if is_custom else meta["default"],
                "is_custom": is_custom,
                "updated_at": custom.get("updated_at") if is_custom and custom else None,
            })
        return result

    @staticmethod
    def set_banner(game_key: str, banner_filename: str, admin_id: int = None):
        if game_key not in GameBanner.DEFAULT_BANNERS:
            raise ValueError(f"Unsupported game key: {game_key}")
        execute_db(
            """
            INSERT INTO game_banners (game_key, banner_image, updated_by)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE banner_image = VALUES(banner_image), updated_by = VALUES(updated_by)
            """,
            (game_key, banner_filename, admin_id),
        )

    @staticmethod
    def reset_banner(game_key: str):
        if game_key not in GameBanner.DEFAULT_BANNERS:
            raise ValueError(f"Unsupported game key: {game_key}")
        execute_db("DELETE FROM game_banners WHERE game_key = %s", (game_key,))


class SupportTicket:
    """Support & Dispute Management Ticket Model with Tournament-wise Admin Assignment & History."""

    CATEGORIES = (
        "Match Result Dispute",
        "Incorrect Leaderboard Points",
        "Tournament Registration Issue",
        "Room ID / Password Issue",
        "Payment / Entry Fee Issue",
        "Player / Team Complaint",
        "Account / Login Issue",
        "Website / Technical Issue",
        "Other",
    )

    LEGACY_CATEGORY_ALIASES = {
        "Match Result Issue": "Match Result Dispute",
    }

    ALLOWED_STATUSES = ("Open", "In Progress", "Resolved", "Closed")
    DISPLAY_STATUSES = ("Pending", "Under Review", "Resolved", "Rejected")
    ASSIGNMENT_STATUSES = ("Assigned", "Unassigned", "Main Admin")
    STATUS_MAP = {
        "Pending": "Open",
        "Open": "Open",
        "Under Review": "In Progress",
        "In Progress": "In Progress",
        "Resolved": "Resolved",
        "Rejected": "Closed",
        "Closed": "Closed",
    }
    DISPLAY_STATUS_MAP = {
        "Open": "Pending",
        "In Progress": "Under Review",
        "Resolved": "Resolved",
        "Closed": "Rejected",
    }

    @staticmethod
    def normalize_category(category: str) -> str:
        cat = (category or "").strip()
        return SupportTicket.LEGACY_CATEGORY_ALIASES.get(cat, cat)

    @staticmethod
    def normalize_status(status: str) -> str:
        return SupportTicket.STATUS_MAP.get((status or "").strip(), "")

    @staticmethod
    def display_status(status: str) -> str:
        return SupportTicket.DISPLAY_STATUS_MAP.get((status or "").strip(), status or "Pending")

    @staticmethod
    def generate_ticket_code(ticket_id: int, year: int = None) -> str:
        target_year = year or datetime.now().year
        return f"AX-{target_year}-{int(ticket_id):05d}"

    @staticmethod
    def resolve_assignee(tournament_id: int = None) -> tuple[int | None, str]:
        """
        Determine responsible admin for a ticket:
        1. Tournament ticket -> active assigned tournament admin (who can manage that game).
        2. Tournament with no assigned admin -> (None, 'Unassigned') for Main Admin.
        3. General ticket (no tournament_id) -> primary active Super Admin ('Main Admin').
        """
        if tournament_id:
            tourney = query_db("SELECT id, game FROM tournaments WHERE id = %s", (int(tournament_id),), one=True)
            if tourney:
                candidates = query_db(
                    """
                    SELECT a.id, a.role
                    FROM admin_tournament_assignments ata
                    JOIN admins a ON a.id = ata.admin_id
                    WHERE ata.tournament_id = %s AND a.status = 'active' AND a.role != 'superadmin'
                    ORDER BY ata.id ASC
                    """,
                    (int(tournament_id),),
                ) or []
                for cand in candidates:
                    if Admin.can_manage_game(cand["id"], cand["role"], tourney.get("game")):
                        return cand["id"], "Assigned"
            return None, "Unassigned"

        main_admin = query_db(
            "SELECT id FROM admins WHERE role = 'superadmin' AND status = 'active' ORDER BY id ASC LIMIT 1",
            one=True,
        )
        if main_admin:
            return main_admin["id"], "Main Admin"
        return None, "Unassigned"

    @staticmethod
    def record_history(
        ticket_id: int,
        event_type: str = None,
        old_status: str = None,
        new_status: str = None,
        old_admin_id: int = None,
        new_admin_id: int = None,
        changed_by_admin_id: int = None,
        note: str = None,
    ):
        def _admin_name(aid):
            if not aid:
                return None
            row = query_db("SELECT username FROM admins WHERE id = %s", (int(aid),), one=True)
            return row["username"] if row else None

        full_note = f"[{event_type}] {note}" if event_type and note else (note or event_type)
        execute_db(
            """
            INSERT INTO support_ticket_history (
                ticket_id, changed_by_admin_id, changed_by_admin_name,
                old_status, new_status,
                old_assigned_admin_id, new_assigned_admin_id,
                old_assigned_admin_name, new_assigned_admin_name,
                note
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                ticket_id,
                changed_by_admin_id,
                _admin_name(changed_by_admin_id),
                old_status,
                new_status,
                old_admin_id,
                new_admin_id,
                _admin_name(old_admin_id),
                _admin_name(new_admin_id),
                full_note,
            ),
        )

    @staticmethod
    def get_history(ticket_id: int) -> list:
        return (
            query_db(
                """
                SELECT h.*,
                       COALESCE(h.old_assigned_admin_name, oa.username) AS old_admin_name,
                       COALESCE(h.new_assigned_admin_name, na.username) AS new_admin_name,
                       COALESCE(h.changed_by_admin_name, ca.username) AS changed_by_admin_name
                FROM support_ticket_history h
                LEFT JOIN admins oa ON oa.id = h.old_assigned_admin_id
                LEFT JOIN admins na ON na.id = h.new_assigned_admin_id
                LEFT JOIN admins ca ON ca.id = h.changed_by_admin_id
                WHERE h.ticket_id = %s
                ORDER BY h.changed_at ASC, h.id ASC
                """,
                (ticket_id,),
            )
            or []
        )

    @staticmethod
    def create(
        user_id: int,
        category: str,
        subject: str,
        description: str,
        tournament_id: int = None,
        attachment: str = None,
    ) -> dict:
        import uuid
        norm_cat = SupportTicket.normalize_category(category)
        assigned_admin_id, assignment_status = SupportTicket.resolve_assignee(tournament_id)
        temp_code = f"TMP-{uuid.uuid4().hex[:20]}"

        with get_db_cursor(commit=True) as (cursor, _):
            cursor.execute(
                """
                INSERT INTO support_tickets (
                    ticket_code, user_id, tournament_id, assigned_admin_id,
                    assignment_status, assigned_at, category,
                    subject, description, attachment, status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Open')
                """,
                (
                    temp_code,
                    user_id,
                    tournament_id,
                    assigned_admin_id,
                    assignment_status,
                    datetime.now() if assigned_admin_id else None,
                    norm_cat,
                    subject.strip(),
                    description.strip(),
                    attachment,
                ),
            )
            ticket_id = cursor.lastrowid
            ticket_code = SupportTicket.generate_ticket_code(ticket_id)
            cursor.execute(
                "UPDATE support_tickets SET ticket_code = %s WHERE ticket_id = %s",
                (ticket_code, ticket_id),
            )

        SupportTicket.record_history(
            ticket_id=ticket_id,
            event_type="Created",
            new_status="Pending",
            new_admin_id=assigned_admin_id,
            note=f"Ticket created ({assignment_status})",
        )
        if assigned_admin_id:
            SupportTicket.record_history(
                ticket_id=ticket_id,
                event_type="Assigned",
                new_admin_id=assigned_admin_id,
                note=f"Auto-assigned ({assignment_status})",
            )
        return SupportTicket.get_by_id(ticket_id)

    @staticmethod
    def get_by_user(user_id: int) -> list:
        return (
            query_db(
                """
                SELECT st.*, t.title AS tournament_title, t.game AS tournament_game,
                       aa.username AS assigned_admin_name
                FROM support_tickets st
                LEFT JOIN tournaments t ON t.id = st.tournament_id
                LEFT JOIN admins aa ON aa.id = st.assigned_admin_id
                WHERE st.user_id = %s
                ORDER BY st.created_at DESC, st.ticket_id DESC
                """,
                (user_id,),
            )
            or []
        )

    @staticmethod
    def get_by_id(ticket_id: int):
        return query_db(
            """
            SELECT st.*,
                   u.name AS user_name,
                   u.email AS user_email,
                   u.in_game_uid AS user_uid,
                   t.title AS tournament_title,
                   t.game AS tournament_game,
                   aa.username AS assigned_admin_name,
                   aa.role AS assigned_admin_role
            FROM support_tickets st
            JOIN users u ON u.id = st.user_id
            LEFT JOIN tournaments t ON t.id = st.tournament_id
            LEFT JOIN admins aa ON aa.id = st.assigned_admin_id
            WHERE st.ticket_id = %s
            """,
            (ticket_id,),
            one=True,
        )

    @staticmethod
    def get_by_code(ticket_code: str):
        return query_db(
            """
            SELECT st.*,
                   u.name AS user_name,
                   u.email AS user_email,
                   t.title AS tournament_title,
                   t.game AS tournament_game,
                   aa.username AS assigned_admin_name,
                   aa.role AS assigned_admin_role
            FROM support_tickets st
            JOIN users u ON u.id = st.user_id
            LEFT JOIN tournaments t ON t.id = st.tournament_id
            LEFT JOIN admins aa ON aa.id = st.assigned_admin_id
            WHERE st.ticket_code = %s
            """,
            (ticket_code.strip(),),
            one=True,
        )

    @staticmethod
    def can_admin_access(admin_id: int, admin_role: str, ticket: dict) -> bool:
        if not ticket or not admin_id:
            return False
        if admin_role == "superadmin":
            return True
        if ticket.get("assigned_admin_id") and int(ticket["assigned_admin_id"]) == int(admin_id):
            return True
        if ticket.get("tournament_id"):
            return AdminAssignment.can_manage_tournament(admin_id, admin_role, int(ticket["tournament_id"]))
        return False

    @staticmethod
    def _admin_scope_clause(admin_id: int = None, admin_role: str = "superadmin") -> tuple[str, list]:
        if not admin_id or admin_role == "superadmin":
            return "", []
        assigned_t_ids = AdminAssignment.get_assigned_tournament_ids(admin_id)
        if assigned_t_ids:
            placeholders = ",".join(["%s"] * len(assigned_t_ids))
            return f" AND (st.assigned_admin_id = %s OR st.tournament_id IN ({placeholders}))", [admin_id, *assigned_t_ids]
        return " AND st.assigned_admin_id = %s", [admin_id]

    @staticmethod
    def get_stats(admin_id: int = None, admin_role: str = "superadmin") -> dict:
        scope_sql, scope_params = SupportTicket._admin_scope_clause(admin_id, admin_role)
        row = query_db(
            f"""
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN st.status = 'Open' THEN 1 ELSE 0 END) AS pending,
                SUM(CASE WHEN st.status = 'In Progress' THEN 1 ELSE 0 END) AS under_review,
                SUM(CASE WHEN st.status = 'Resolved' THEN 1 ELSE 0 END) AS resolved,
                SUM(CASE WHEN st.status = 'Closed' THEN 1 ELSE 0 END) AS rejected,
                SUM(CASE WHEN st.assignment_status = 'Unassigned' THEN 1 ELSE 0 END) AS unassigned
            FROM support_tickets st
            WHERE 1=1 {scope_sql}
            """,
            tuple(scope_params) if scope_params else None,
            one=True,
        ) or {}
        return {
            "total": int(row.get("total") or 0),
            "pending": int(row.get("pending") or 0),
            "under_review": int(row.get("under_review") or 0),
            "resolved": int(row.get("resolved") or 0),
            "rejected": int(row.get("rejected") or 0),
            "unassigned": int(row.get("unassigned") or 0),
        }

    @staticmethod
    def get_all_admin(
        status: str = None,
        category: str = None,
        tournament_id: int = None,
        search: str = None,
        sort: str = "newest",
        admin_id: int = None,
        admin_role: str = "superadmin",
        assignment_status: str = None,
        date_from: str = None,
        date_to: str = None,
        assigned_admin_id: int = None,
    ) -> list:
        scope_sql, scope_params = SupportTicket._admin_scope_clause(admin_id, admin_role)
        query = f"""
            SELECT st.*,
                   u.name AS user_name,
                   u.email AS user_email,
                   u.in_game_uid AS user_uid,
                   t.title AS tournament_title,
                   t.game AS tournament_game,
                   aa.username AS assigned_admin_name,
                   aa.role AS assigned_admin_role
            FROM support_tickets st
            JOIN users u ON u.id = st.user_id
            LEFT JOIN tournaments t ON t.id = st.tournament_id
            LEFT JOIN admins aa ON aa.id = st.assigned_admin_id
            WHERE 1=1 {scope_sql}
        """
        params = list(scope_params)
        norm_status = SupportTicket.normalize_status(status) if status else ""
        if norm_status:
            query += " AND st.status = %s"
            params.append(norm_status)
        if category:
            norm_cat = SupportTicket.normalize_category(category)
            if norm_cat in SupportTicket.CATEGORIES:
                query += " AND st.category = %s"
                params.append(norm_cat)
        if tournament_id:
            query += " AND st.tournament_id = %s"
            params.append(int(tournament_id))
        if assigned_admin_id:
            query += " AND st.assigned_admin_id = %s"
            params.append(int(assigned_admin_id))
        if assignment_status and assignment_status in SupportTicket.ASSIGNMENT_STATUSES:
            query += " AND st.assignment_status = %s"
            params.append(assignment_status)
        if date_from:
            query += " AND DATE(st.created_at) >= %s"
            params.append(date_from)
        if date_to:
            query += " AND DATE(st.created_at) <= %s"
            params.append(date_to)
        if search and search.strip():
            like = f"%{search.strip()}%"
            query += " AND (st.ticket_code LIKE %s OR st.subject LIKE %s OR u.name LIKE %s OR u.email LIKE %s)"
            params.extend([like, like, like, like])

        if sort == "oldest":
            query += " ORDER BY st.created_at ASC, st.ticket_id ASC"
        else:
            query += " ORDER BY st.created_at DESC, st.ticket_id DESC"
        return query_db(query, tuple(params) if params else None) or []

    @staticmethod
    def update_by_admin(ticket_id: int, status: str, admin_reply: str = None, admin_id: int = None):
        norm_status = SupportTicket.normalize_status(status)
        if not norm_status:
            raise ValueError(f"Invalid ticket status: {status}")

        old_ticket = SupportTicket.get_by_id(ticket_id)
        old_display_status = SupportTicket.display_status(old_ticket.get("status")) if old_ticket else None
        old_reply = (old_ticket.get("admin_reply") or "").strip() if old_ticket else ""

        clean_reply = admin_reply.strip() if isinstance(admin_reply, str) and admin_reply.strip() else None
        if norm_status in ("Resolved", "Closed"):
            execute_db(
                """
                UPDATE support_tickets
                SET status = %s,
                    admin_reply = %s,
                    resolved_at = COALESCE(resolved_at, NOW())
                WHERE ticket_id = %s
                """,
                (norm_status, clean_reply, ticket_id),
            )
        else:
            execute_db(
                """
                UPDATE support_tickets
                SET status = %s,
                    admin_reply = %s,
                    resolved_at = NULL
                WHERE ticket_id = %s
                """,
                (norm_status, clean_reply, ticket_id),
            )

        new_display_status = SupportTicket.display_status(norm_status)
        if old_display_status != new_display_status:
            SupportTicket.record_history(
                ticket_id=ticket_id,
                event_type="Status Changed",
                old_status=old_display_status,
                new_status=new_display_status,
                changed_by_admin_id=admin_id,
                note=f"Status updated from {old_display_status} to {new_display_status}",
            )
        if clean_reply and clean_reply != old_reply:
            SupportTicket.record_history(
                ticket_id=ticket_id,
                event_type="Reply Added",
                changed_by_admin_id=admin_id,
                note="Admin response saved",
            )
        return SupportTicket.get_by_id(ticket_id)

    @staticmethod
    def reassign_ticket(ticket_id: int, new_admin_id: int = None, changed_by_admin_id: int = None, note: str = None):
        ticket = SupportTicket.get_by_id(ticket_id)
        if not ticket:
            return None
        old_admin_id = ticket.get("assigned_admin_id")
        if new_admin_id:
            target = Admin.get_by_id(int(new_admin_id))
            if not target or target.get("status") != "active":
                raise ValueError("Target administrator is inactive or does not exist.")
            new_status = "Main Admin" if target.get("role") == "superadmin" else "Assigned"
            execute_db(
                "UPDATE support_tickets SET assigned_admin_id = %s, assignment_status = %s, assigned_at = NOW() WHERE ticket_id = %s",
                (int(new_admin_id), new_status, ticket_id),
            )
        else:
            execute_db(
                "UPDATE support_tickets SET assigned_admin_id = NULL, assignment_status = 'Unassigned', assigned_at = NULL WHERE ticket_id = %s",
                (ticket_id,),
            )

        SupportTicket.record_history(
            ticket_id=ticket_id,
            event_type="Reassigned",
            old_admin_id=old_admin_id,
            new_admin_id=int(new_admin_id) if new_admin_id else None,
            changed_by_admin_id=changed_by_admin_id,
            note=note or "Ticket reassigned by Super Admin",
        )
        return SupportTicket.get_by_id(ticket_id)

    @staticmethod
    def sync_tournament_assignments(tournament_ids: list, changed_by_admin_id: int = None) -> int:
        """
        Transfer Pending ('Open') and Under Review ('In Progress') tickets when a tournament's
        responsible admin changes, while preserving Resolved and Rejected ('Closed') ticket history.
        Returns total number of transferred tickets.
        """
        transferred = 0
        seen_tids = set()
        for raw_tid in (tournament_ids or []):
            try:
                tid = int(raw_tid)
            except (TypeError, ValueError):
                continue
            if tid in seen_tids:
                continue
            seen_tids.add(tid)

            new_admin_id, new_assign_status = SupportTicket.resolve_assignee(tid)
            open_tickets = query_db(
                """
                SELECT ticket_id, assigned_admin_id, assignment_status
                FROM support_tickets
                WHERE tournament_id = %s AND status IN ('Open', 'In Progress')
                """,
                (tid,),
            ) or []

            for tk in open_tickets:
                old_admin_id = tk.get("assigned_admin_id")
                old_assign_status = tk.get("assignment_status")
                if old_admin_id == new_admin_id and old_assign_status == new_assign_status:
                    continue

                if new_admin_id:
                    execute_db(
                        "UPDATE support_tickets SET assigned_admin_id = %s, assignment_status = %s, assigned_at = NOW() WHERE ticket_id = %s",
                        (new_admin_id, new_assign_status, tk["ticket_id"]),
                    )
                else:
                    execute_db(
                        "UPDATE support_tickets SET assigned_admin_id = NULL, assignment_status = 'Unassigned', assigned_at = NULL WHERE ticket_id = %s",
                        (tk["ticket_id"],),
                    )

                SupportTicket.record_history(
                    ticket_id=tk["ticket_id"],
                    event_type="Reassigned",
                    old_admin_id=old_admin_id,
                    new_admin_id=new_admin_id,
                    changed_by_admin_id=changed_by_admin_id,
                    note="Tournament admin changed — open ticket transferred",
                )
                transferred += 1
        return transferred


