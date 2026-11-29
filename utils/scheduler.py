import os
import time
import threading
from datetime import datetime, date, timedelta, time as dtime
from utils.db import query_db, execute_db
from utils.mail import send_room_credentials_email
from utils.helper import create_user_notification
from utils.logger import app_logger, error_logger

# Singleton thread control
_scheduler_thread = None
_scheduler_stop_event = threading.Event()


def parse_tournament_match_datetime(match_date, match_time):
    """Safely parses match_date and match_time into a datetime object."""
    if not match_date or not match_time:
        return None
    try:
        if isinstance(match_date, str):
            m_date = datetime.strptime(match_date, "%Y-%m-%d").date()
        elif isinstance(match_date, date):
            m_date = match_date
        else:
            return None

        if isinstance(match_time, timedelta):
            total_seconds = int(match_time.total_seconds())
            hours, rem = divmod(total_seconds, 3600)
            minutes, seconds = divmod(rem, 60)
            m_time = dtime(hours, minutes, seconds)
        elif isinstance(match_time, dtime):
            m_time = match_time
        elif isinstance(match_time, str):
            m_time = datetime.strptime(match_time.split(".")[0], "%H:%M:%S").time()
        else:
            return None

        return datetime.combine(m_date, m_time)
    except Exception as e:
        error_logger.warning(f"Error parsing tournament match datetime: {e}")
        return None


def dispatch_tournament_room_credentials(tourney_id: int, is_manual_override: bool = False) -> dict:
    """
    Dispatches room credentials for a tournament to all registered team captains.
    Idempotent and records detailed delivery statuses in email_logs.
    """
    summary = {
        "tournament_id": tourney_id,
        "total_teams": 0,
        "sent_count": 0,
        "failed_count": 0,
        "errors": []
    }

    tourney = query_db("SELECT * FROM tournaments WHERE id = %s", (tourney_id,), one=True)
    if not tourney:
        summary["errors"].append(f"Tournament #{tourney_id} not found.")
        return summary

    room_id = tourney.get("room_id")
    room_password = tourney.get("room_password")

    if not room_id or not room_password:
        summary["errors"].append("Room ID and Room Password are not configured.")
        return summary

    teams = query_db(
        "SELECT * FROM teams WHERE tournament_id = %s AND registration_status = 'Approved'",
        (tourney_id,)
    )
    summary["total_teams"] = len(teams)

    if not teams:
        execute_db(
            """
            UPDATE tournaments
            SET room_release_status = 'Scheduled', last_email_status = 'No approved registered teams to dispatch'
            WHERE id = %s
            """,
            (tourney_id,)
        )
        return summary

    # Mark tournament as In Progress to prevent race conditions during loop
    execute_db(
        """
        UPDATE tournaments
        SET room_release_status = 'In Progress'
        WHERE id = %s
        """,
        (tourney_id,)
    )

    for team in teams:
        team_name = team.get("team_name", "Team")
        leader_name = team.get("leader_name", "Captain")
        leader_email = team.get("leader_email")
        user_id = team.get("user_id")

        if not leader_email:
            continue

        # Check if already logged as sent for this tournament (idempotency check unless manual resend)
        if not is_manual_override:
            existing_sent = query_db(
                "SELECT id FROM email_logs WHERE tournament_id = %s AND recipient_email = %s AND status = 'Sent'",
                (tourney_id, leader_email),
                one=True
            )
            if existing_sent:
                summary["sent_count"] += 1
                continue

        # Queue log entry
        log_id, _ = execute_db(
            """
            INSERT INTO email_logs (tournament_id, recipient_email, recipient_name, team_name, subject, status)
            VALUES (%s, %s, %s, %s, %s, 'Queued')
            """,
            (
                tourney_id,
                leader_email,
                leader_name,
                team_name,
                f"Room Access Credentials: {tourney['title']}"
            )
        )

        # Send SMTP Email
        success = False
        error_msg = None
        try:
            success = send_room_credentials_email(
                team_name=team_name,
                leader_name=leader_name,
                leader_email=leader_email,
                tournament_title=tourney["title"],
                room_id=room_id,
                room_password=room_password,
                match_date=str(tourney.get("match_date", "")),
                match_time=str(tourney.get("match_time", "")),
                game_name=str(tourney.get("game", ""))
            )
            if not success:
                error_msg = "SMTP not configured or authentication failed"
        except Exception as e:
            error_msg = str(e)
            success = False

        if success:
            summary["sent_count"] += 1
            execute_db(
                "UPDATE email_logs SET status = 'Sent', sent_at = NOW(), error_message = NULL WHERE id = %s",
                (log_id,)
            )
        else:
            summary["failed_count"] += 1
            execute_db(
                "UPDATE email_logs SET status = 'Failed', error_message = %s WHERE id = %s",
                (error_msg or "SMTP transmission error", log_id)
            )
            summary["errors"].append(f"Failed to send to {leader_email}: {error_msg}")

        # In-App User Notification
        if user_id:
            try:
                create_user_notification(
                    user_id=user_id,
                    title=f"Room Access Live: {tourney['title']}",
                    message=f"Room credentials have been emailed to {leader_email}. Check your email to join.",
                    notif_type="match"
                )
            except Exception as e:
                error_logger.warning(f"Error creating user notification: {e}")

    # Update tournament final status based on actual delivery
    final_status = f"Dispatched: {summary['sent_count']} sent, {summary['failed_count']} failed ({datetime.now().strftime('%d %b %H:%M')})"
    if summary["sent_count"] > 0:
        execute_db(
            """
            UPDATE tournaments 
            SET room_release_status = 'Released', credentials_released_at = NOW(),
                room_credentials_sent = 1, last_email_status = %s
            WHERE id = %s
            """,
            (final_status, tourney_id)
        )
    elif summary["failed_count"] > 0:
        execute_db(
            """
            UPDATE tournaments 
            SET room_release_status = 'Failed', room_credentials_sent = 0, last_email_status = %s
            WHERE id = %s
            """,
            (final_status, tourney_id)
        )
    else:
        execute_db(
            """
            UPDATE tournaments 
            SET room_release_status = 'Released', credentials_released_at = NOW(), last_email_status = %s
            WHERE id = %s
            """,
            (final_status, tourney_id)
        )

    app_logger.info(f"Room credential dispatch finished for Tourney #{tourney_id}: {summary}")
    return summary


def dispatch_match_room_credentials(match_id: int, is_manual_override: bool = False) -> dict:
    """
    Dispatches room credentials for a specific match to all registered team captains.
    Used when per-match credentials are set.
    """
    summary = {
        "match_id": match_id,
        "total_teams": 0,
        "sent_count": 0,
        "failed_count": 0,
        "errors": []
    }

    match = query_db(
        """
        SELECT m.*, t.title as tournament_title, t.game as tournament_game
        FROM matches m
        JOIN tournaments t ON m.tournament_id = t.id
        WHERE m.id = %s
        """,
        (match_id,),
        one=True
    )

    if not match:
        summary["errors"].append(f"Match #{match_id} not found.")
        return summary

    room_id = match.get("room_id")
    room_password = match.get("room_password")

    if not room_id or not room_password:
        summary["errors"].append("Room ID and Room Password are not configured for this match.")
        return summary

    teams = query_db(
        "SELECT * FROM teams WHERE tournament_id = %s AND registration_status = 'Approved'",
        (match["tournament_id"],)
    )
    summary["total_teams"] = len(teams)

    if not teams:
        execute_db(
            """
            UPDATE matches
            SET room_release_status = 'Scheduled'
            WHERE id = %s
            """,
            (match_id,)
        )
        return summary

    # Mark match as In Progress to prevent duplicate race conditions
    execute_db(
        """
        UPDATE matches
        SET room_release_status = 'In Progress'
        WHERE id = %s
        """,
        (match_id,)
    )

    for team in teams:
        team_name = team.get("team_name", "Team")
        leader_name = team.get("leader_name", "Captain")
        leader_email = team.get("leader_email")
        user_id = team.get("user_id")

        if not leader_email:
            continue

        # Check if already sent for this match
        if not is_manual_override:
            existing_sent = query_db(
                "SELECT id FROM email_logs WHERE match_id = %s AND recipient_email = %s AND status = 'Sent'",
                (match_id, leader_email),
                one=True
            )
            if existing_sent:
                summary["sent_count"] += 1
                continue

        # Queue log entry
        log_id, _ = execute_db(
            """
            INSERT INTO email_logs (tournament_id, match_id, recipient_email, recipient_name, team_name, subject, status)
            VALUES (%s, %s, %s, %s, %s, %s, 'Queued')
            """,
            (
                match["tournament_id"],
                match_id,
                leader_email,
                leader_name,
                team_name,
                f"Match {match['match_number']} Room Access: {match['tournament_title']}"
            )
        )

        # Send SMTP Email
        success = False
        error_msg = None
        try:
            success = send_room_credentials_email(
                team_name=team_name,
                leader_name=leader_name,
                leader_email=leader_email,
                tournament_title=f"{match['tournament_title']} - Match {match['match_number']}",
                room_id=room_id,
                room_password=room_password,
                match_date=str(match.get("match_time", "") or ""),
                match_time="",
                game_name=str(match.get("tournament_game", ""))
            )
        except Exception as e:
            error_msg = str(e)
            success = False

        if success:
            summary["sent_count"] += 1
            execute_db(
                "UPDATE email_logs SET status = 'Sent', sent_at = NOW(), error_message = NULL WHERE id = %s",
                (log_id,)
            )
        else:
            summary["failed_count"] += 1
            execute_db(
                "UPDATE email_logs SET status = 'Failed', error_message = %s WHERE id = %s",
                (error_msg or "SMTP transmission error", log_id)
            )

        # In-App User Notification (Zero raw password leakage)
        if user_id:
            try:
                create_user_notification(
                    user_id=user_id,
                    title=f"Match {match['match_number']} Room Access: {match['tournament_title']}",
                    message=f"Match {match['match_number']} ({match.get('map_name', 'TBD')}) credentials have been emailed to captain ({leader_email}).",
                    notif_type="match"
                )
            except Exception as e:
                error_logger.warning(f"Error creating user notification: {e}")

    # Finalize match room release status based on delivery
    if summary["sent_count"] > 0:
        execute_db(
            """
            UPDATE matches
            SET room_release_status = 'Released', credentials_released_at = NOW()
            WHERE id = %s
            """,
            (match_id,)
        )
    elif summary["failed_count"] > 0:
        execute_db(
            """
            UPDATE matches
            SET room_release_status = 'Failed'
            WHERE id = %s
            """,
            (match_id,)
        )
    else:
        execute_db(
            """
            UPDATE matches
            SET room_release_status = 'Released'
            WHERE id = %s
            """,
            (match_id,)
        )

    app_logger.info(f"Match room credential dispatch finished for Match #{match_id}: {summary}")
    return summary


def check_and_process_scheduled_credentials():
    """
    Background worker cycle that inspects upcoming tournaments and triggers credential dispatch
    when current time reaches the configured release lead time (default: 15 mins before match).
    """
    now = datetime.now()
    try:
        # Look for tournaments with credentials configured that are not yet released
        pending_tourneys = query_db(
            """
            SELECT id, title, room_id, room_password, match_date, match_time, 
                   release_lead_minutes, room_release_status, room_credentials_sent
            FROM tournaments
            WHERE room_id IS NOT NULL AND room_id != ''
              AND (room_release_status != 'Released' OR room_credentials_sent = 0)
              AND status NOT IN ('Cancelled', 'Completed')
            """
        )

        for t in pending_tourneys:
            match_dt = parse_tournament_match_datetime(t.get("match_date"), t.get("match_time"))
            if not match_dt:
                continue

            lead_mins = t.get("release_lead_minutes") or 15
            release_dt = match_dt - timedelta(minutes=lead_mins)

            # If current time is within or past release window, dispatch!
            if now >= release_dt:
                app_logger.info(
                    f"Scheduled release window reached for Tournament #{t['id']} '{t['title']}'. Dispatching credentials now."
                )
                dispatch_tournament_room_credentials(t["id"], is_manual_override=False)

        # Look for individual matches with credentials configured that are not yet released
        pending_matches = query_db(
            """
            SELECT m.id, m.match_number, m.room_id, m.room_password, m.match_time, m.start_time,
                   m.release_lead_minutes, m.room_release_status,
                   tour.match_date as tour_date, tour.match_time as tour_time, tour.title as tour_title
            FROM matches m
            JOIN tournaments tour ON m.tournament_id = tour.id
            WHERE m.room_id IS NOT NULL AND m.room_id != ''
              AND (m.room_release_status != 'Released' OR m.room_release_status IS NULL)
              AND m.status NOT IN ('Cancelled', 'Completed')
            """
        )

        for m in (pending_matches or []):
            m_dt = m.get("start_time") or m.get("match_time")
            if not m_dt:
                m_dt = parse_tournament_match_datetime(m.get("tour_date"), m.get("tour_time"))
            elif isinstance(m_dt, str):
                try:
                    m_dt = datetime.strptime(m_dt.split(".")[0], "%Y-%m-%d %H:%M:%S")
                except Exception:
                    try:
                        m_dt = datetime.strptime(m_dt.split(".")[0], "%Y-%m-%d %H:%M")
                    except Exception:
                        m_dt = parse_tournament_match_datetime(m.get("tour_date"), m.get("tour_time"))

            if not m_dt:
                continue

            lead_mins = m.get("release_lead_minutes") or 15
            release_dt = m_dt - timedelta(minutes=lead_mins)

            if now >= release_dt:
                app_logger.info(
                    f"Scheduled release window reached for Match #{m['id']} (Round {m['match_number']}). Dispatching credentials now."
                )
                dispatch_match_room_credentials(m["id"], is_manual_override=False)

    except Exception as e:
        error_logger.error(f"Error during scheduled credential check cycle: {e}")


def _scheduler_loop():
    """Background polling loop for scheduled match credential dispatching."""
    app_logger.info("ArenaX Match Credential Scheduler background thread started.")
    while not _scheduler_stop_event.is_set():
        check_and_process_scheduled_credentials()
        # Sleep for 30 seconds between checks
        _scheduler_stop_event.wait(30)
    app_logger.info("ArenaX Match Credential Scheduler background thread stopped.")


def start_scheduler():
    """Starts the background credential scheduler if not already running."""
    global _scheduler_thread

    # In development mode with reloader, Flask spawns two processes.
    # Only start the scheduler in the reloader child (where WERKZEUG_RUN_MAIN == "true"),
    # not in the initial parent process (where it's unset).
    if os.environ.get("WERKZEUG_RUN_MAIN") is None and os.environ.get("FLASK_DEBUG", "").lower() in ("1", "true"):
        return

    if _scheduler_thread is None or not _scheduler_thread.is_alive():
        _scheduler_stop_event.clear()
        _scheduler_thread = threading.Thread(target=_scheduler_loop, daemon=True, name="ArenaX-Scheduler")
        _scheduler_thread.start()


def stop_scheduler():
    """Signals the scheduler thread to stop gracefully."""
    _scheduler_stop_event.set()
