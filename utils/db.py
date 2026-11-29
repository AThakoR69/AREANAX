import mysql.connector
from mysql.connector import pooling, Error
from config import Config
from utils.logger import error_logger, app_logger
from contextlib import contextmanager

# Global connection pool
_db_pool = None


def init_db_pool():
    """Initializes the MySQL connection pool."""
    global _db_pool
    try:
        _db_pool = pooling.MySQLConnectionPool(
            pool_name=Config.MYSQL_POOL_NAME,
            pool_size=Config.MYSQL_POOL_SIZE,
            pool_reset_session=True,
            host=Config.MYSQL_HOST,
            port=Config.MYSQL_PORT,
            user=Config.MYSQL_USER,
            password=Config.MYSQL_PASSWORD,
            database=Config.MYSQL_DATABASE,
            charset="utf8mb4",
            collation="utf8mb4_unicode_ci",
            autocommit=False
        )
        app_logger.info("MySQL connection pool initialized successfully.")
        ensure_database_schema()
    except Error as e:
        error_logger.error(f"Error initializing MySQL connection pool: {e}")
        _db_pool = None


def ensure_database_schema():
    """
    Safely verifies and applies any missing columns or tables needed for
    Google OAuth, Match Room Email Scheduling, and Live Leaderboards.
    Runs idempotently on application startup.
    """
    try:
        conn = get_raw_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT TABLE_NAME, COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = %s",
            (Config.MYSQL_DATABASE,)
        )
        existing_cols = {(row[0].lower(), row[1].lower()) for row in cursor.fetchall()}

        cursor.execute(
            "SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA = %s",
            (Config.MYSQL_DATABASE,)
        )
        existing_tables = {row[0].lower() for row in cursor.fetchall()}

        def column_exists(table, column):
            return (table.lower(), column.lower()) in existing_cols

        def table_exists(table):
            return table.lower() in existing_tables

        # 1. users: make password_hash nullable
        try:
            cursor.execute("ALTER TABLE users MODIFY COLUMN password_hash VARCHAR(255) NULL")
            conn.commit()
        except Exception:
            pass

        # 2. users: auth_provider
        if not column_exists("users", "auth_provider"):
            try:
                cursor.execute("ALTER TABLE users ADD COLUMN auth_provider ENUM('local', 'google') DEFAULT 'local' AFTER password_hash")
                conn.commit()
            except Exception as e:
                error_logger.warning(f"Could not add auth_provider: {e}")

        # 3. users: google_id
        if not column_exists("users", "google_id"):
            try:
                cursor.execute("ALTER TABLE users ADD COLUMN google_id VARCHAR(100) NULL AFTER auth_provider")
                conn.commit()
            except Exception as e:
                error_logger.warning(f"Could not add google_id: {e}")

        # 4. tournaments: release_lead_minutes
        if not column_exists("tournaments", "release_lead_minutes"):
            try:
                cursor.execute("ALTER TABLE tournaments ADD COLUMN release_lead_minutes INT DEFAULT 15 AFTER room_credentials_sent")
                conn.commit()
            except Exception as e:
                error_logger.warning(f"Could not add release_lead_minutes: {e}")

        # 5. tournaments: room_release_status
        if not column_exists("tournaments", "room_release_status"):
            try:
                cursor.execute("ALTER TABLE tournaments ADD COLUMN room_release_status ENUM('Locked', 'Scheduled', 'Released', 'Failed') DEFAULT 'Locked' AFTER release_lead_minutes")
                conn.commit()
            except Exception as e:
                error_logger.warning(f"Could not add room_release_status: {e}")

        # 6. tournaments: credentials_released_at
        if not column_exists("tournaments", "credentials_released_at"):
            try:
                cursor.execute("ALTER TABLE tournaments ADD COLUMN credentials_released_at DATETIME NULL AFTER room_release_status")
                conn.commit()
            except Exception as e:
                error_logger.warning(f"Could not add credentials_released_at: {e}")

        # 7. tournaments: last_email_status
        if not column_exists("tournaments", "last_email_status"):
            try:
                cursor.execute("ALTER TABLE tournaments ADD COLUMN last_email_status VARCHAR(255) DEFAULT NULL AFTER credentials_released_at")
                conn.commit()
            except Exception as e:
                error_logger.warning(f"Could not add last_email_status: {e}")

        # 8. matches: status ENUM update
        try:
            cursor.execute("ALTER TABLE matches MODIFY COLUMN status ENUM('Scheduled', 'Registration Open', 'Registration Closed', 'Room Details Released', 'Live', 'Completed', 'Cancelled', 'Result Pending', 'Result Published') DEFAULT 'Scheduled'")
            conn.commit()
        except Exception:
            pass

        # 9. matches: room_id
        if not column_exists("matches", "room_id"):
            try:
                cursor.execute("ALTER TABLE matches ADD COLUMN room_id VARCHAR(100) NULL AFTER map_name")
                conn.commit()
            except Exception:
                pass

        # 10. matches: room_password
        if not column_exists("matches", "room_password"):
            try:
                cursor.execute("ALTER TABLE matches ADD COLUMN room_password VARCHAR(100) NULL AFTER room_id")
                conn.commit()
            except Exception:
                pass

        # 11. matches: start_time
        if not column_exists("matches", "start_time"):
            try:
                cursor.execute("ALTER TABLE matches ADD COLUMN start_time DATETIME NULL AFTER match_time")
                conn.commit()
            except Exception:
                pass

        # 12. matches: end_time
        if not column_exists("matches", "end_time"):
            try:
                cursor.execute("ALTER TABLE matches ADD COLUMN end_time DATETIME NULL AFTER start_time")
                conn.commit()
            except Exception:
                pass

        # 13. email_logs table
        try:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS email_logs (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    tournament_id INT NULL,
                    match_id INT NULL,
                    recipient_email VARCHAR(150) NOT NULL,
                    recipient_name VARCHAR(100) NULL,
                    team_name VARCHAR(100) NULL,
                    subject VARCHAR(255) NOT NULL,
                    status ENUM('Queued', 'Sent', 'Failed') DEFAULT 'Queued',
                    error_message TEXT NULL,
                    sent_at DATETIME NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_email_log_tourney (tournament_id),
                    INDEX idx_email_log_match (match_id),
                    INDEX idx_email_log_status (status)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)
            conn.commit()
        except Exception as e:
            error_logger.warning(f"Could not create email_logs table: {e}")

        # Add match_id column if missing (for older migrations)
        if not column_exists("email_logs", "match_id"):
            try:
                cursor.execute("ALTER TABLE email_logs ADD COLUMN match_id INT NULL AFTER tournament_id")
                cursor.execute("ALTER TABLE email_logs ADD INDEX idx_email_log_match (match_id)")
                conn.commit()
                app_logger.info("Added match_id column to email_logs table")
            except Exception as e:
                error_logger.warning(f"Could not add match_id column to email_logs: {e}")

        # 14. users: is_verified
        if not column_exists("users", "is_verified"):
            try:
                cursor.execute("ALTER TABLE users ADD COLUMN is_verified TINYINT(1) DEFAULT 1 AFTER status")
                conn.commit()
                app_logger.info("Added is_verified column to users table")
            except Exception as e:
                error_logger.warning(f"Could not add is_verified column to users: {e}")

        # 15. tournaments: results_finalized, roster_size, release_lead_minutes, room_release_status
        for col in ["results_finalized", "roster_size", "release_lead_minutes", "room_release_status"]:
            if not column_exists("tournaments", col):
                try:
                    if col == "results_finalized":
                        cursor.execute("ALTER TABLE tournaments ADD COLUMN results_finalized TINYINT(1) DEFAULT 0 AFTER status")
                    elif col == "roster_size":
                        cursor.execute("ALTER TABLE tournaments ADD COLUMN roster_size INT DEFAULT 4 AFTER max_teams")
                    elif col == "release_lead_minutes":
                        cursor.execute("ALTER TABLE tournaments ADD COLUMN release_lead_minutes INT DEFAULT 15 AFTER room_password")
                    elif col == "room_release_status":
                        cursor.execute("ALTER TABLE tournaments ADD COLUMN room_release_status VARCHAR(50) DEFAULT 'Scheduled' AFTER room_credentials_sent")
                    conn.commit()
                    app_logger.info(f"Added {col} column to tournaments table")
                except Exception as e:
                    error_logger.warning(f"Could not add {col} column to tournaments: {e}")

        # 16. matches: room_id, room_password, release_lead_minutes, room_release_status, start_time
        for col in ["room_id", "room_password", "release_lead_minutes", "room_release_status", "start_time"]:
            if not column_exists("matches", col):
                try:
                    if col == "room_id":
                        cursor.execute("ALTER TABLE matches ADD COLUMN room_id VARCHAR(100) NULL AFTER map_name")
                    elif col == "room_password":
                        cursor.execute("ALTER TABLE matches ADD COLUMN room_password VARCHAR(100) NULL AFTER room_id")
                    elif col == "release_lead_minutes":
                        cursor.execute("ALTER TABLE matches ADD COLUMN release_lead_minutes INT DEFAULT 15 AFTER room_password")
                    elif col == "room_release_status":
                        cursor.execute("ALTER TABLE matches ADD COLUMN room_release_status VARCHAR(50) DEFAULT 'Scheduled' AFTER release_lead_minutes")
                    elif col == "start_time":
                        cursor.execute("ALTER TABLE matches ADD COLUMN start_time DATETIME NULL AFTER match_time")
                    conn.commit()
                    app_logger.info(f"Added {col} column to matches table")
                except Exception as e:
                    error_logger.warning(f"Could not add {col} column to matches: {e}")

        # 17. email_verifications table for OTP
        if not table_exists("email_verifications"):
            try:
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS email_verifications (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        email VARCHAR(150) NOT NULL UNIQUE,
                        name VARCHAR(100) NOT NULL,
                        password_hash VARCHAR(255) NOT NULL,
                        contact VARCHAR(20) NULL,
                        otp_hash VARCHAR(255) NOT NULL,
                        attempts INT DEFAULT 0,
                        expires_at DATETIME NOT NULL,
                        last_sent_at DATETIME NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        INDEX idx_email_verif_expires (expires_at)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
                """)
                conn.commit()
                app_logger.info("Created email_verifications table")
            except Exception as e:
                error_logger.warning(f"Could not create email_verifications table: {e}")

        # 18. player_match_scores table for individual player statistics
        if not table_exists("player_match_scores"):
            try:
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS player_match_scores (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        tournament_id INT NOT NULL,
                        match_id INT NOT NULL,
                        team_id INT NOT NULL,
                        player_id INT NULL,
                        player_name VARCHAR(100) NOT NULL,
                        in_game_uid VARCHAR(50) NULL,
                        kills INT DEFAULT 0,
                        damage INT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        INDEX idx_pms_tournament (tournament_id),
                        INDEX idx_pms_match (match_id),
                        INDEX idx_pms_team (team_id),
                        INDEX idx_pms_uid (in_game_uid)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
                """)
                conn.commit()
                app_logger.info("Created player_match_scores table")
            except Exception as e:
                error_logger.warning(f"Could not create player_match_scores table: {e}")
            except Exception as e:
                error_logger.warning(f"Could not add is_verified: {e}")

        # 15. email_verifications table for OTP registration verification
        try:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS email_verifications (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    email VARCHAR(150) NOT NULL UNIQUE,
                    name VARCHAR(100) NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    contact VARCHAR(20) NULL,
                    otp_hash VARCHAR(255) NOT NULL,
                    attempts INT DEFAULT 0,
                    expires_at DATETIME NOT NULL,
                    last_sent_at DATETIME NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_ev_email (email),
                    INDEX idx_ev_expires (expires_at)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)
            conn.commit()
        except Exception as e:
            error_logger.warning(f"Could not create email_verifications table: {e}")

        # 16. team_players: ensure player_role supports Free Fire, BGMI, and CODM roles
        try:
            cursor.execute("ALTER TABLE team_players MODIFY COLUMN player_role VARCHAR(50) DEFAULT 'Assaulter'")
            conn.commit()
        except Exception as e:
            error_logger.warning(f"Could not modify team_players.player_role: {e}")

        # 17. player_match_scores table for individual player statistics & MVP tracking
        try:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS player_match_scores (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    tournament_id INT NOT NULL,
                    match_id INT NOT NULL,
                    team_id INT NOT NULL,
                    player_id INT NULL,
                    player_name VARCHAR(100) NOT NULL,
                    in_game_uid VARCHAR(50) NULL,
                    kills INT NOT NULL DEFAULT 0,
                    damage INT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE,
                    FOREIGN KEY (match_id) REFERENCES matches(id) ON DELETE CASCADE,
                    FOREIGN KEY (team_id) REFERENCES teams(id) ON DELETE CASCADE,
                    UNIQUE KEY unique_match_player (match_id, team_id, player_name),
                    INDEX idx_pms_tourney (tournament_id),
                    INDEX idx_pms_match (match_id),
                    INDEX idx_pms_team (team_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)
            conn.commit()
        except Exception as e:
            error_logger.warning(f"Could not create player_match_scores table: {e}")

        # Missing individual stats stay NULL instead of a fabricated 0.
        if table_exists("player_match_scores"):
            try:
                cursor.execute("ALTER TABLE player_match_scores MODIFY COLUMN kills INT NULL DEFAULT NULL")
                conn.commit()
            except Exception as e:
                error_logger.warning(f"Could not allow NULL player kills: {e}")

        # 18. tournaments: results_finalized (winner/MVP/certificate gate)
        if not column_exists("tournaments", "results_finalized"):
            try:
                cursor.execute("ALTER TABLE tournaments ADD COLUMN results_finalized TINYINT(1) DEFAULT 0 AFTER status")
                conn.commit()
            except Exception as e:
                error_logger.warning(f"Could not add results_finalized: {e}")

        # 19. tournaments: roster_size
        if not column_exists("tournaments", "roster_size"):
            try:
                cursor.execute("ALTER TABLE tournaments ADD COLUMN roster_size INT NOT NULL DEFAULT 4 AFTER max_teams")
                conn.commit()
            except Exception as e:
                error_logger.warning(f"Could not add roster_size: {e}")

        # 20. matches: credential scheduling columns
        if not column_exists("matches", "release_lead_minutes"):
            try:
                cursor.execute("ALTER TABLE matches ADD COLUMN release_lead_minutes INT DEFAULT 15 AFTER room_password")
                conn.commit()
            except Exception:
                pass
        if not column_exists("matches", "room_release_status"):
            try:
                cursor.execute("ALTER TABLE matches ADD COLUMN room_release_status ENUM('Locked', 'Scheduled', 'Released', 'Failed') DEFAULT 'Locked' AFTER release_lead_minutes")
                conn.commit()
            except Exception:
                pass
        if not column_exists("matches", "credentials_released_at"):
            try:
                cursor.execute("ALTER TABLE matches ADD COLUMN credentials_released_at DATETIME NULL AFTER room_release_status")
                conn.commit()
            except Exception:
                pass

        # 21. winner certificates
        try:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS winner_certificates (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    certificate_uid VARCHAR(64) NOT NULL UNIQUE,
                    tournament_id INT NOT NULL,
                    team_id INT NOT NULL,
                    file_name VARCHAR(255) NOT NULL,
                    status ENUM('Active', 'Invalid') DEFAULT 'Active',
                    generated_at DATETIME NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE,
                    FOREIGN KEY (team_id) REFERENCES teams(id) ON DELETE CASCADE,
                    INDEX idx_cert_tourney (tournament_id),
                    INDEX idx_cert_team (team_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)
            conn.commit()
        except Exception as e:
            error_logger.warning(f"Could not create winner_certificates table: {e}")

        # 22. user_game_uids (Support up to 3 Game UIDs per user with game association)
        try:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS user_game_uids (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    game VARCHAR(50) NOT NULL,
                    in_game_uid VARCHAR(50) NOT NULL,
                    in_game_name VARCHAR(100) NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    UNIQUE KEY uq_user_game (user_id, game),
                    INDEX idx_user_uid (user_id),
                    INDEX idx_game_uid (game, in_game_uid),
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)
            conn.commit()
            # Auto-migrate legacy user in_game_uid into user_game_uids if not migrated
            cursor.execute("""
                INSERT IGNORE INTO user_game_uids (user_id, game, in_game_uid)
                SELECT id, 'Free Fire', in_game_uid
                FROM users
                WHERE in_game_uid IS NOT NULL AND TRIM(in_game_uid) != ''
            """)
            conn.commit()
        except Exception as e:
            error_logger.warning(f"Could not verify user_game_uids table: {e}")

        # 23. admin_tournament_assignments (Super Admin assignment of tournaments to Admins)
        try:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS admin_tournament_assignments (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    admin_id INT NOT NULL,
                    tournament_id INT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE KEY uq_admin_tournament (admin_id, tournament_id),
                    INDEX idx_ata_admin (admin_id),
                    INDEX idx_ata_tournament (tournament_id),
                    FOREIGN KEY (admin_id) REFERENCES admins(id) ON DELETE CASCADE,
                    FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)
            conn.commit()
        except Exception as e:
            error_logger.warning(f"Could not verify admin_tournament_assignments table: {e}")

        # 24. admins: status column
        if not column_exists("admins", "status"):
            try:
                cursor.execute("ALTER TABLE admins ADD COLUMN status ENUM('active', 'inactive') DEFAULT 'active' AFTER role")
                conn.commit()
            except Exception as e:
                error_logger.warning(f"Could not add status to admins: {e}")

        # 25. news: likes_count, author_name & news_likes table
        if not column_exists("news", "author_name"):
            try:
                cursor.execute("ALTER TABLE news ADD COLUMN author_name VARCHAR(100) DEFAULT 'ArenaX Official Org' AFTER image")
                conn.commit()
            except Exception:
                pass
        if not column_exists("news", "likes_count"):
            try:
                cursor.execute("ALTER TABLE news ADD COLUMN likes_count INT DEFAULT 0 AFTER author_name")
                conn.commit()
            except Exception:
                pass

        try:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS news_likes (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    news_id INT NOT NULL,
                    user_id INT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE KEY uq_news_user (news_id, user_id),
                    INDEX idx_nl_news (news_id),
                    INDEX idx_nl_user (user_id),
                    FOREIGN KEY (news_id) REFERENCES news(id) ON DELETE CASCADE,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)
            conn.commit()
        except Exception as e:
            error_logger.warning(f"Could not verify news_likes table: {e}")

        # 26. admins: can_create_tournaments
        if not column_exists("admins", "can_create_tournaments"):
            try:
                cursor.execute("ALTER TABLE admins ADD COLUMN can_create_tournaments TINYINT(1) DEFAULT 0 AFTER role")
                conn.commit()
            except Exception as e:
                error_logger.warning(f"Could not add can_create_tournaments to admins: {e}")

        # 27. admins: allowed_games
        if not column_exists("admins", "allowed_games"):
            try:
                cursor.execute("ALTER TABLE admins ADD COLUMN allowed_games VARCHAR(255) DEFAULT 'BGMI,Free Fire,Call of Duty: Mobile' AFTER can_create_tournaments")
                conn.commit()
            except Exception as e:
                error_logger.warning(f"Could not add allowed_games to admins: {e}")

        # 28. leaderboard: wins (Update 6.0)
        if not column_exists("leaderboard", "wins"):
            try:
                cursor.execute("ALTER TABLE leaderboard ADD COLUMN wins INT DEFAULT 0 AFTER matches_played")
                conn.commit()
                app_logger.info("Added wins column to leaderboard table")
            except Exception as e:
                error_logger.warning(f"Could not add wins to leaderboard: {e}")

        # 29. banned_records table (Update 7.0 - Advanced Ban System)
        try:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS banned_records (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    ban_type ENUM('email', 'uid') NOT NULL,
                    email VARCHAR(150) DEFAULT NULL,
                    game VARCHAR(50) DEFAULT NULL,
                    in_game_uid VARCHAR(50) DEFAULT NULL,
                    reason TEXT NOT NULL,
                    banned_by_admin_id INT DEFAULT NULL,
                    admin_username VARCHAR(100) DEFAULT NULL,
                    status ENUM('active', 'revoked') DEFAULT 'active',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    revoked_at TIMESTAMP NULL DEFAULT NULL,
                    revoked_by_admin_id INT DEFAULT NULL,
                    FOREIGN KEY (banned_by_admin_id) REFERENCES admins(id) ON DELETE SET NULL,
                    FOREIGN KEY (revoked_by_admin_id) REFERENCES admins(id) ON DELETE SET NULL,
                    INDEX idx_ban_type (ban_type),
                    INDEX idx_ban_email (email),
                    INDEX idx_ban_uid_game (game, in_game_uid),
                    INDEX idx_ban_status (status)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)
            conn.commit()
        except Exception as e:
            error_logger.warning(f"Could not verify banned_records table: {e}")

        # 30. team_edit_logs table (Update 7.0 - Registration Editing Audit)
        try:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS team_edit_logs (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    team_id INT NOT NULL,
                    tournament_id INT NOT NULL,
                    edited_by_user_id INT DEFAULT NULL,
                    changes_summary TEXT NOT NULL,
                    previous_data JSON DEFAULT NULL,
                    updated_data JSON DEFAULT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (team_id) REFERENCES teams(id) ON DELETE CASCADE,
                    FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE,
                    FOREIGN KEY (edited_by_user_id) REFERENCES users(id) ON DELETE SET NULL,
                    INDEX idx_team_edit_team (team_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)
            conn.commit()
        except Exception as e:
            error_logger.warning(f"Could not verify team_edit_logs table: {e}")

        # 31. teams: updated_at column
        if not column_exists("teams", "updated_at"):
            try:
                cursor.execute("ALTER TABLE teams ADD COLUMN updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP AFTER created_at")
                conn.commit()
            except Exception as e:
                error_logger.warning(f"Could not add updated_at to teams: {e}")

        # 32. game_banners table for Featured Titles cover art management (Super Admin)
        try:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS game_banners (
                    game_key VARCHAR(64) PRIMARY KEY,
                    banner_image VARCHAR(255) NOT NULL,
                    updated_by INT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)
            conn.commit()
        except Exception as e:
            error_logger.warning(f"Could not verify game_banners table: {e}")

        # 33. support_tickets table for Support & Dispute Management System
        try:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS support_tickets (
                    ticket_id INT(11) NOT NULL AUTO_INCREMENT,
                    ticket_code VARCHAR(30) NOT NULL,
                    user_id INT(11) NOT NULL,
                    tournament_id INT(11) DEFAULT NULL,
                    category VARCHAR(100) NOT NULL,
                    subject VARCHAR(200) NOT NULL,
                    description TEXT NOT NULL,
                    attachment VARCHAR(255) DEFAULT NULL,
                    status ENUM('Open', 'In Progress', 'Resolved', 'Closed') NOT NULL DEFAULT 'Open',
                    admin_reply TEXT DEFAULT NULL,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    resolved_at DATETIME DEFAULT NULL,
                    PRIMARY KEY (ticket_id),
                    UNIQUE KEY uq_support_ticket_code (ticket_code),
                    KEY idx_support_user (user_id),
                    KEY idx_support_tournament (tournament_id),
                    KEY idx_support_status (status),
                    KEY idx_support_created (created_at),
                    CONSTRAINT fk_support_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                    CONSTRAINT fk_support_tournament FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE SET NULL
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)
            conn.commit()
        except Exception as e:
            error_logger.warning(f"Could not verify support_tickets table: {e}")

        # 34. notifications.link column for clickable complaint/resource links (Support Part 4)
        if table_exists("notifications") and not column_exists("notifications", "link"):
            try:
                cursor.execute("ALTER TABLE notifications ADD COLUMN link VARCHAR(255) DEFAULT NULL AFTER type")
                conn.commit()
            except Exception as e:
                error_logger.warning(f"Could not add link column to notifications: {e}")

        # 35. Support FAQ entry (Support Part 4 - safe idempotent insert)
        if table_exists("faqs"):
            try:
                faq_q = "How can I report an issue or dispute?"
                faq_a = (
                    "Players can submit complaints related to match results, incorrect leaderboard points, "
                    "payment issues, or tournament registration problems through the ArenaX Support & Dispute System. "
                    "Our admin team will review the submitted complaint and take appropriate action to resolve the issue."
                )
                cursor.execute("SELECT id FROM faqs WHERE question = %s LIMIT 1", (faq_q,))
                if not cursor.fetchone():
                    cursor.execute("SELECT COALESCE(MAX(display_order), 0) + 1 FROM faqs")
                    next_order = cursor.fetchone()[0]
                    cursor.execute(
                        "INSERT INTO faqs (question, answer, display_order) VALUES (%s, %s, %s)",
                        (faq_q, faq_a, next_order),
                    )
                    conn.commit()
            except Exception as e:
                error_logger.warning(f"Could not insert support FAQ: {e}")

        # 36. Single Active Session tokens on users and admins
        if table_exists("users") and not column_exists("users", "active_session_token"):
            try:
                cursor.execute("ALTER TABLE users ADD COLUMN active_session_token VARCHAR(128) DEFAULT NULL AFTER status")
                conn.commit()
            except Exception as e:
                error_logger.warning(f"Could not add active_session_token to users: {e}")

        if table_exists("admins") and not column_exists("admins", "active_session_token"):
            try:
                cursor.execute("ALTER TABLE admins ADD COLUMN active_session_token VARCHAR(128) DEFAULT NULL AFTER status")
                conn.commit()
            except Exception as e:
                error_logger.warning(f"Could not add active_session_token to admins: {e}")

        # 37. Server-side last_activity_at for 30-minute inactivity timeout
        if table_exists("users") and not column_exists("users", "last_activity_at"):
            try:
                cursor.execute("ALTER TABLE users ADD COLUMN last_activity_at DATETIME DEFAULT NULL AFTER active_session_token")
                conn.commit()
            except Exception as e:
                error_logger.warning(f"Could not add last_activity_at to users: {e}")

        if table_exists("admins") and not column_exists("admins", "last_activity_at"):
            try:
                cursor.execute("ALTER TABLE admins ADD COLUMN last_activity_at DATETIME DEFAULT NULL AFTER active_session_token")
                conn.commit()
            except Exception as e:
                error_logger.warning(f"Could not add last_activity_at to admins: {e}")

        # 38. login_attempts table for brute-force rate limiting
        try:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS login_attempts (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    identifier VARCHAR(150) NOT NULL,
                    ip_address VARCHAR(45) NOT NULL,
                    attempts INT NOT NULL DEFAULT 0,
                    locked_until DATETIME DEFAULT NULL,
                    last_attempt_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    UNIQUE KEY uq_login_attempt (identifier, ip_address),
                    INDEX idx_login_locked (locked_until)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)
            conn.commit()
        except Exception as e:
            error_logger.warning(f"Could not verify login_attempts table: {e}")

        # 39. Tournament-wise Support & Dispute Assignment + History (Part 1)
        if table_exists("support_tickets"):
            if not column_exists("support_tickets", "assigned_admin_id"):
                try:
                    cursor.execute("ALTER TABLE support_tickets ADD COLUMN assigned_admin_id INT(11) DEFAULT NULL AFTER tournament_id")
                    cursor.execute("ALTER TABLE support_tickets ADD INDEX idx_st_assigned_admin (assigned_admin_id)")
                    cursor.execute("ALTER TABLE support_tickets ADD CONSTRAINT fk_st_assigned_admin FOREIGN KEY (assigned_admin_id) REFERENCES admins(id) ON DELETE SET NULL")
                    conn.commit()
                except Exception as e:
                    error_logger.warning(f"Could not add assigned_admin_id to support_tickets: {e}")

            if not column_exists("support_tickets", "assignment_status"):
                try:
                    cursor.execute("ALTER TABLE support_tickets ADD COLUMN assignment_status ENUM('Assigned', 'Unassigned', 'Main Admin') NOT NULL DEFAULT 'Unassigned' AFTER assigned_admin_id")
                    cursor.execute("UPDATE support_tickets SET assignment_status = 'Assigned' WHERE assigned_admin_id IS NOT NULL")
                    conn.commit()
                except Exception as e:
                    error_logger.warning(f"Could not add assignment_status to support_tickets: {e}")

            if not column_exists("support_tickets", "assigned_at"):
                try:
                    cursor.execute("ALTER TABLE support_tickets ADD COLUMN assigned_at DATETIME DEFAULT NULL AFTER assignment_status")
                    conn.commit()
                except Exception as e:
                    error_logger.warning(f"Could not add assigned_at to support_tickets: {e}")

        try:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS support_ticket_history (
                    id INT(11) NOT NULL AUTO_INCREMENT,
                    ticket_id INT(11) NOT NULL,
                    changed_by_admin_id INT(11) DEFAULT NULL,
                    changed_by_admin_name VARCHAR(100) DEFAULT NULL,
                    old_status VARCHAR(30) DEFAULT NULL,
                    new_status VARCHAR(30) DEFAULT NULL,
                    old_assigned_admin_id INT(11) DEFAULT NULL,
                    new_assigned_admin_id INT(11) DEFAULT NULL,
                    old_assigned_admin_name VARCHAR(100) DEFAULT NULL,
                    new_assigned_admin_name VARCHAR(100) DEFAULT NULL,
                    note TEXT DEFAULT NULL,
                    changed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (id),
                    KEY fk_sth_admin (changed_by_admin_id),
                    KEY idx_sth_ticket (ticket_id),
                    CONSTRAINT fk_sth_admin FOREIGN KEY (changed_by_admin_id) REFERENCES admins(id) ON DELETE SET NULL,
                    CONSTRAINT fk_sth_ticket FOREIGN KEY (ticket_id) REFERENCES support_tickets(ticket_id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)
            conn.commit()
        except Exception as e:
            error_logger.warning(f"Could not verify support_ticket_history table: {e}")

        cursor.close()
        conn.close()
        app_logger.info("Database schema verification and auto-migration completed successfully.")
    except Exception as e:
        error_logger.error(f"Error during schema verification: {e}")


def get_raw_connection():
    """Returns a direct or pooled MySQL connection."""
    global _db_pool
    if _db_pool is None:
        init_db_pool()

    if _db_pool:
        try:
            return _db_pool.get_connection()
        except Error as e:
            error_logger.warning(f"Failed to get pooled connection, creating direct connection: {e}")

    # Fallback to direct connection if pooling fails
    return mysql.connector.connect(
        host=Config.MYSQL_HOST,
        port=Config.MYSQL_PORT,
        user=Config.MYSQL_USER,
        password=Config.MYSQL_PASSWORD,
        database=Config.MYSQL_DATABASE,
        charset="utf8mb4",
        collation="utf8mb4_unicode_ci",
        autocommit=False
    )


@contextmanager
def get_db_cursor(commit=False, dictionary=True):
    """
    Context manager for database transactions.
    Automatically handles connection closing, commit, and rollback on error.
    """
    conn = get_raw_connection()
    cursor = conn.cursor(dictionary=dictionary)
    try:
        yield cursor, conn
        if commit:
            conn.commit()
    except Exception as e:
        conn.rollback()
        error_logger.error(f"Database transaction rolled back due to error: {e}")
        raise e
    finally:
        try:
            cursor.close()
            conn.close()
        except Exception:
    
            pass


def query_db(query, args=(), one=False, dictionary=True):
    """
    Executes a SELECT query safely with parameters and returns dictionary rows.
    """
    with get_db_cursor(commit=False, dictionary=dictionary) as (cursor, _):
        cursor.execute(query, args)
        rv = cursor.fetchall()
        return (rv[0] if rv else None) if one else rv


def execute_db(query, args=(), commit=True):
    """
    Executes an INSERT, UPDATE, or DELETE query and returns (lastrowid, rowcount).
    """
    with get_db_cursor(commit=commit, dictionary=True) as (cursor, _):
        cursor.execute(query, args)
        return cursor.lastrowid, cursor.rowcount


def execute_many_db(query, seq_of_args=(), commit=True):
    """
    Executes executemany for batch operations.
    """
    with get_db_cursor(commit=commit, dictionary=True) as (cursor, _):
        cursor.executemany(query, seq_of_args)
        return cursor.rowcount
