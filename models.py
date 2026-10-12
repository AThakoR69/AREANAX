from utils.db import query_db, execute_db, execute_many_db
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime


class User:
    """User / Player Data Model"""

    @staticmethod
    def get_by_id(user_id: int):
        return query_db("SELECT * FROM users WHERE id = %s", (user_id,), one=True)

    @staticmethod
    def get_by_email(email: str):
        return query_db("SELECT * FROM users WHERE email = %s", (email.strip().lower(),), one=True)

    @staticmethod
    def create(name: str, email: str, password: str = None, in_game_uid: str = None, contact: str = None, auth_provider: str = 'local'):
        if password:
            hashed_password = generate_password_hash(password)
        else:
            hashed_password = None
        
        user_id, _ = execute_db(
            """
            INSERT INTO users (name, email, password_hash, in_game_uid, contact, auth_provider)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (name.strip(), email.strip().lower(), hashed_password, in_game_uid, contact, auth_provider)
        )
        return user_id

    @staticmethod
    def verify_password(stored_hash: str, password: str) -> bool:
        if stored_hash is None:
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


class Admin:
    """Administrator Data Model"""

    @staticmethod
    def get_by_id(admin_id: int):
        return query_db("SELECT * FROM admins WHERE id = %s", (admin_id,), one=True)

    @staticmethod
    def get_by_email_or_username(identifier: str):
        return query_db(
            "SELECT * FROM admins WHERE email = %s OR username = %s",
            (identifier.strip().lower(), identifier.strip()),
            one=True
        )

    @staticmethod
    def verify_password(stored_hash: str, password: str) -> bool:
        return check_password_hash(stored_hash, password)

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
    def create(title, game, description, banner_image, entry_fee, prize_pool, slots, match_format, match_date, match_time, rules):
        tourney_id, _ = execute_db(
            """
            INSERT INTO tournaments 
            (title, game, description, banner_image, entry_fee, prize_pool, slots, max_teams, match_format, status, match_date, match_time, rules)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'Upcoming', %s, %s, %s)
            """,
            (title, game, description, banner_image, entry_fee, prize_pool, slots, slots, match_format, match_date, match_time, rules)
        )
        return tourney_id

    @staticmethod
    def update(tourney_id, title, game, description, banner_image, entry_fee, prize_pool, slots, match_format, status, match_date, match_time, rules):
        if banner_image:
            execute_db(
                """
                UPDATE tournaments 
                SET title=%s, game=%s, description=%s, banner_image=%s, entry_fee=%s, prize_pool=%s, 
                    slots=%s, match_format=%s, status=%s, match_date=%s, match_time=%s, rules=%s
                WHERE id = %s
                """,
                (title, game, description, banner_image, entry_fee, prize_pool, slots, match_format, status, match_date, match_time, rules, tourney_id)
            )
        else:
            execute_db(
                """
                UPDATE tournaments 
                SET title=%s, game=%s, description=%s, entry_fee=%s, prize_pool=%s, 
                    slots=%s, match_format=%s, status=%s, match_date=%s, match_time=%s, rules=%s
                WHERE id = %s
                """,
                (title, game, description, entry_fee, prize_pool, slots, match_format, status, match_date, match_time, rules, tourney_id)
            )

    @staticmethod
    def update_room_credentials(tourney_id: int, room_id: str, room_password: str):
        execute_db(
            "UPDATE tournaments SET room_id = %s, room_password = %s, room_credentials_sent = 1 WHERE id = %s",
            (room_id, room_password, tourney_id)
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
        return query_db(
            """
            SELECT t.*, tour.title AS tournament_title, tour.game AS tournament_game, 
                   tour.status AS tournament_status, tour.room_id, tour.room_password,
                   tour.match_date, tour.match_time
            FROM teams t
            JOIN tournaments tour ON t.tournament_id = tour.id
            WHERE t.user_id = %s
            ORDER BY t.id DESC
            """,
            (user_id,)
        )

    @staticmethod
    def create(tournament_id, user_id, team_name, leader_name, leader_email, leader_uid, leader_phone, logo_image="default_team.png"):
        team_id, _ = execute_db(
            """
            INSERT INTO teams 
            (tournament_id, user_id, team_name, leader_name, leader_email, leader_uid, leader_phone, logo_image, registration_status, payment_status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'Approved', 'Free')
            """,
            (tournament_id, user_id, team_name, leader_name, leader_email, leader_uid, leader_phone, logo_image)
        )
        return team_id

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


class Match:
    """Match Scheduling Model"""

    @staticmethod
    def get_by_tournament(tournament_id: int):
        return query_db("SELECT * FROM matches WHERE tournament_id = %s ORDER BY match_number ASC", (tournament_id,))

    @staticmethod
    def create(tournament_id: int, match_number: int, map_name: str, match_time=None):
        match_id, _ = execute_db(
            "INSERT INTO matches (tournament_id, match_number, map_name, match_time, status) VALUES (%s, %s, %s, %s, 'Scheduled')",
            (tournament_id, match_number, map_name, match_time)
        )
        return match_id

    @staticmethod
    def count():
        res = query_db("SELECT COUNT(id) as count FROM matches", one=True)
        return res["count"] if res else 0


class Leaderboard:
    """Overall Leaderboard Standings Model"""

    @staticmethod
    def get_for_tournament(tournament_id: int):
        return query_db(
            """
            SELECT 
                l.*,
                t.team_name,
                t.logo_image,
                t.leader_name
            FROM leaderboard l
            JOIN teams t ON l.team_id = t.id
            WHERE l.tournament_id = %s
            ORDER BY l.final_rank ASC, l.total_points DESC
            """,
            (tournament_id,)
        )
