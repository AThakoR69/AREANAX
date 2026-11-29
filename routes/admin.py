import os
import secrets
from flask import Blueprint, render_template, request, redirect, url_for, session, flash, jsonify
from models import Admin, Tournament, Team, Match, User, Leaderboard, Scoreboard
from utils.helper import (
    admin_required,
    log_admin_activity,
    create_user_notification,
    check_login_rate_limit,
    record_failed_login,
    clear_login_attempts,
)
from utils.db import query_db, execute_db
from utils.mail import send_room_credentials_email
from utils.validation import allowed_file, sanitize_filename_secure
from config import Config
from utils.logger import admin_logger

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/login", methods=["GET", "POST"])
def admin_login():
    if "admin_id" in session:
        return redirect(url_for("admin.dashboard"))

    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip()
        password = request.form.get("password", "")

        if not identifier or not password:
            flash("Please enter both username/email and password.", "danger")
            return render_template("admin/admin_login.html")

        client_ip = request.remote_addr or "0.0.0.0"
        is_locked, rem_secs = check_login_rate_limit(f"admin:{identifier}", client_ip)
        if is_locked:
            mins = max(1, (rem_secs + 59) // 60)
            flash(f"Too many failed admin login attempts. Please wait {mins} minute(s).", "danger")
            return render_template("admin/admin_login.html"), 429

        admin = Admin.get_by_email_or_username(identifier)
        if not admin or not Admin.verify_password(admin["password_hash"], password):
            record_failed_login(f"admin:{identifier}", client_ip)
            flash("Invalid administrator credentials.", "danger")
            return render_template("admin/admin_login.html")

        if admin.get("status") == "inactive":
            flash("Your administrator account is inactive or disabled. Contact Super Admin.", "danger")
            return render_template("admin/admin_login.html")

        clear_login_attempts(f"admin:{identifier}", client_ip)

        # Prevent session fixation & record per-session inactivity timestamp (allows multi-browser login)
        import time
        raw_token = secrets.token_urlsafe(48)
        Admin.set_active_session(admin["id"], raw_token)
        session.clear()
        session["admin_id"] = admin["id"]
        session["admin_username"] = admin["username"]
        session["admin_email"] = admin["email"]
        session["admin_role"] = admin["role"]
        session["admin_session_token"] = raw_token
        session["admin_last_activity"] = int(time.time())

        Admin.update_last_login(admin["id"])
        log_admin_activity("Admin Login", "Authentication", f"Logged in from {request.remote_addr}")

        flash(f"Welcome back, Administrator {admin['username']}!", "success")
        return redirect(url_for("admin.dashboard"))

    return render_template("admin/admin_login.html")


@admin_bp.route("/logout")
def logout():
    admin_id = session.get("admin_id")
    if admin_id:
        Admin.clear_active_session(admin_id, session.get("admin_session_token"))
    log_admin_activity("Admin Logout", "Authentication")
    session.clear()
    flash("Administrator session logged out.", "info")
    return redirect(url_for("admin.admin_login"))


@admin_bp.route("/dashboard")
@admin_required
def dashboard():
    from models import AdminAssignment
    admin_role = session.get("admin_role", "admin")
    admin_id = session.get("admin_id")

    if admin_role == "superadmin":
        total_users = User.count()
        total_tournaments = Tournament.count()
        total_teams = Team.count()
        total_matches = Match.count()

        upcoming_t = query_db("SELECT COUNT(id) as count FROM tournaments WHERE status = 'Upcoming'", one=True)
        ongoing_t = query_db("SELECT COUNT(id) as count FROM tournaments WHERE status = 'Ongoing'", one=True)
        completed_t = query_db("SELECT COUNT(id) as count FROM tournaments WHERE status = 'Completed'", one=True)

        scheduled_m = query_db("SELECT COUNT(id) as count FROM matches WHERE status = 'Scheduled'", one=True)
        completed_m = query_db("SELECT COUNT(id) as count FROM matches WHERE status = 'Completed'", one=True)
        pending_m = query_db("SELECT COUNT(id) as count FROM matches WHERE status NOT IN ('Completed', 'Cancelled')", one=True)
        
        awaiting_res = query_db(
            """
            SELECT COUNT(DISTINCT m.id) as count
            FROM matches m
            LEFT JOIN match_scores ms ON m.id = ms.match_id
            WHERE ms.id IS NULL
            """,
            one=True
        )

        recent_tournaments = query_db("SELECT * FROM tournaments ORDER BY id DESC LIMIT 5")
        recent_teams = query_db(
            """
            SELECT t.*, tour.title as tournament_title, tour.game as tournament_game
            FROM teams t
            JOIN tournaments tour ON t.tournament_id = tour.id
            ORDER BY t.id DESC LIMIT 5
            """
        )
        recent_logs = query_db("SELECT * FROM activity_logs ORDER BY id DESC LIMIT 10")
    else:
        # Assigned tournaments only for normal Admin
        assigned_ids = AdminAssignment.get_assigned_tournament_ids(admin_id)
        if not assigned_ids:
            assigned_ids = [-1]
        
        id_placeholders = ",".join(["%s"] * len(assigned_ids))
        total_users = User.count()
        
        t_count = query_db(f"SELECT COUNT(id) as count FROM tournaments WHERE id IN ({id_placeholders})", tuple(assigned_ids), one=True)
        total_tournaments = t_count["count"] if t_count else 0
        
        team_count = query_db(f"SELECT COUNT(id) as count FROM teams WHERE tournament_id IN ({id_placeholders})", tuple(assigned_ids), one=True)
        total_teams = team_count["count"] if team_count else 0
        
        m_count = query_db(f"SELECT COUNT(id) as count FROM matches WHERE tournament_id IN ({id_placeholders})", tuple(assigned_ids), one=True)
        total_matches = m_count["count"] if m_count else 0

        upcoming_t = query_db(f"SELECT COUNT(id) as count FROM tournaments WHERE status = 'Upcoming' AND id IN ({id_placeholders})", tuple(assigned_ids), one=True)
        ongoing_t = query_db(f"SELECT COUNT(id) as count FROM tournaments WHERE status = 'Ongoing' AND id IN ({id_placeholders})", tuple(assigned_ids), one=True)
        completed_t = query_db(f"SELECT COUNT(id) as count FROM tournaments WHERE status = 'Completed' AND id IN ({id_placeholders})", tuple(assigned_ids), one=True)

        scheduled_m = query_db(f"SELECT COUNT(id) as count FROM matches WHERE status = 'Scheduled' AND tournament_id IN ({id_placeholders})", tuple(assigned_ids), one=True)
        completed_m = query_db(f"SELECT COUNT(id) as count FROM matches WHERE status = 'Completed' AND tournament_id IN ({id_placeholders})", tuple(assigned_ids), one=True)
        pending_m = query_db(f"SELECT COUNT(id) as count FROM matches WHERE status NOT IN ('Completed', 'Cancelled') AND tournament_id IN ({id_placeholders})", tuple(assigned_ids), one=True)

        awaiting_res = query_db(
            f"""
            SELECT COUNT(DISTINCT m.id) as count
            FROM matches m
            LEFT JOIN match_scores ms ON m.id = ms.match_id
            WHERE ms.id IS NULL AND m.tournament_id IN ({id_placeholders})
            """,
            tuple(assigned_ids),
            one=True
        )

        recent_tournaments = query_db(f"SELECT * FROM tournaments WHERE id IN ({id_placeholders}) ORDER BY id DESC LIMIT 5", tuple(assigned_ids))
        recent_teams = query_db(
            f"""
            SELECT t.*, tour.title as tournament_title, tour.game as tournament_game
            FROM teams t
            JOIN tournaments tour ON t.tournament_id = tour.id
            WHERE t.tournament_id IN ({id_placeholders})
            ORDER BY t.id DESC LIMIT 5
            """,
            tuple(assigned_ids)
        )
        recent_logs = query_db("SELECT * FROM activity_logs WHERE admin_id = %s ORDER BY id DESC LIMIT 10", (admin_id,))

    return render_template(
        "admin/dashboard.html",
        admin_role=admin_role,
        total_users=total_users,
        total_tournaments=total_tournaments,
        upcoming_tournaments=upcoming_t["count"] if upcoming_t else 0,
        ongoing_tournaments=ongoing_t["count"] if ongoing_t else 0,
        completed_tournaments=completed_t["count"] if completed_t else 0,
        total_teams=total_teams,
        total_matches=total_matches,
        scheduled_matches=scheduled_m["count"] if scheduled_m else 0,
        completed_matches=completed_m["count"] if completed_m else 0,
        pending_matches=pending_m["count"] if pending_m else 0,
        results_awaiting=awaiting_res["count"] if awaiting_res else 0,
        recent_tournaments=recent_tournaments,
        recent_teams=recent_teams,
        recent_logs=recent_logs
    )


@admin_bp.route("/users")
@admin_required
def users():
    all_users = User.get_all(limit=200)
    return render_template("admin/users.html", users=all_users)


@admin_bp.route("/users/<int:user_id>/toggle-status", methods=["POST"])
@admin_required
def toggle_user_status(user_id):
    from models import Ban
    user = User.get_by_id(user_id)
    if user:
        new_status = "banned" if user["status"] == "active" else "active"
        execute_db("UPDATE users SET status = %s WHERE id = %s", (new_status, user_id))
        admin_id = session.get("admin_id")
        admin_user = session.get("admin_user", "Admin")
        if new_status == "banned":
            if not Ban.is_email_banned(user["email"]):
                try:
                    Ban.ban_email(user["email"], "User suspended via Admin Users Panel", admin_id=admin_id, admin_username=admin_user)
                except Exception:
                    pass
        else:
            active_ban = Ban.get_active_email_ban(user["email"])
            if active_ban:
                Ban.revoke_ban(active_ban["id"], admin_id=admin_id)
        log_admin_activity("Toggle User Status", "Users", f"User {user_id} set to {new_status}")
        flash(f"User {user['name']} status updated to {new_status}.", "success")
    return redirect(url_for("admin.users"))


# ==============================================================================
# Update 7.0: Advanced Ban Management Routes
# ==============================================================================

@admin_bp.route("/bans")
@admin_required
def bans():
    from models import Ban
    admin_role = session.get("admin_role", "admin")
    admin_id = session.get("admin_id")
    allowed_games = Admin.get_allowed_games(admin_id, admin_role)

    ban_type = request.args.get("type", "all")
    game_filter = request.args.get("game", "all")
    status_filter = request.args.get("status", "active")

    all_bans = Ban.get_all(ban_type=ban_type, game=game_filter, status=status_filter)

    return render_template(
        "admin/bans.html",
        bans=all_bans,
        current_type=ban_type,
        current_game=game_filter,
        current_status=status_filter,
        allowed_games=allowed_games,
        is_superadmin=(admin_role == "superadmin")
    )


@admin_bp.route("/bans/create", methods=["POST"])
@admin_required
def create_ban():
    from models import Ban
    admin_role = session.get("admin_role", "admin")
    admin_id = session.get("admin_id")
    admin_user = session.get("admin_user", "Admin")
    allowed_games = Admin.get_allowed_games(admin_id, admin_role)

    ban_type = request.form.get("ban_type", "").strip().lower()
    reason = request.form.get("reason", "").strip()

    if not reason:
        flash("A clear ban reason is mandatory.", "danger")
        return redirect(url_for("admin.bans"))

    try:
        if ban_type == "email":
            email = request.form.get("email", "").strip().lower()
            if not email:
                flash("Please enter a valid email address to ban.", "danger")
                return redirect(url_for("admin.bans"))

            from utils.validation import validate_email
            if not validate_email(email):
                flash("Invalid email format provided.", "danger")
                return redirect(url_for("admin.bans"))

            ban_id = Ban.ban_email(email, reason, admin_id=admin_id, admin_username=admin_user)
            log_admin_activity("Ban Email", "Ban Management", f"Banned email {email} (Ban #{ban_id}). Reason: {reason}")
            flash(f"Successfully banned IGL/player email '{email}'.", "success")

        elif ban_type == "uid":
            game = request.form.get("game", "").strip()
            in_game_uid = request.form.get("in_game_uid", "").strip()

            if not in_game_uid:
                flash("Please enter an in-game UID to ban.", "danger")
                return redirect(url_for("admin.bans"))
            if not game:
                flash("Please select a valid game for the UID ban.", "danger")
                return redirect(url_for("admin.bans"))

            # Permission check: normal admin must be authorized for this game
            if admin_role != "superadmin" and not Admin.can_manage_game(admin_id, admin_role, game):
                flash(f"Access denied. You are not authorized to issue bans for {game}.", "danger")
                return redirect(url_for("admin.bans"))

            from utils.validation import validate_in_game_uid
            if not validate_in_game_uid(in_game_uid):
                flash(f"Invalid UID format '{in_game_uid}'. UID must be 4 to 25 alphanumeric characters.", "danger")
                return redirect(url_for("admin.bans"))

            ban_id = Ban.ban_uid(in_game_uid, game, reason, admin_id=admin_id, admin_username=admin_user)
            log_admin_activity("Ban UID", "Ban Management", f"Banned player UID {in_game_uid} for {game} (Ban #{ban_id}). Reason: {reason}")
            flash(f"Successfully banned player UID '{in_game_uid}' for {game}.", "success")

        else:
            flash("Invalid ban type selected.", "danger")

    except ValueError as ve:
        flash(str(ve), "warning")
    except Exception as e:
        flash(f"Error creating ban: {e}", "danger")

    return redirect(url_for("admin.bans"))


@admin_bp.route("/bans/<int:ban_id>/revoke", methods=["POST"])
@admin_required
def revoke_ban(ban_id):
    from models import Ban
    admin_role = session.get("admin_role", "admin")
    admin_id = session.get("admin_id")

    ban = Ban.get_by_id(ban_id)
    if not ban:
        flash("Ban record not found.", "danger")
        return redirect(url_for("admin.bans"))

    # Permission check for normal admin
    if admin_role != "superadmin":
        if ban.get("ban_type") == "uid":
            game = ban.get("game")
            if not Admin.can_manage_game(admin_id, admin_role, game):
                flash(f"Access denied. You are not authorized to unban players for {game}.", "danger")
                return redirect(url_for("admin.bans"))

    success = Ban.revoke_ban(ban_id, admin_id=admin_id)
    if success:
        target = ban.get("email") if ban.get("ban_type") == "email" else f"{ban.get('in_game_uid')} ({ban.get('game')})"
        log_admin_activity("Revoke Ban", "Ban Management", f"Revoked ban #{ban_id} for {target}")
        flash(f"Ban #{ban_id} successfully revoked for {target}.", "success")
    else:
        flash("Could not revoke ban. Please try again.", "danger")

    return redirect(url_for("admin.bans"))


@admin_bp.route("/tournaments")
@admin_required
def tournaments():
    from models import AdminAssignment
    admin_role = session.get("admin_role", "admin")
    admin_id = session.get("admin_id")

    if admin_role == "superadmin":
        tourneys = query_db(
            """
            SELECT t.*, COUNT(tm.id) as registered_count
            FROM tournaments t
            LEFT JOIN teams tm ON t.id = tm.tournament_id
            GROUP BY t.id
            ORDER BY t.match_date DESC, t.id DESC
            """
        )
    else:
        assigned_ids = AdminAssignment.get_assigned_tournament_ids(admin_id)
        if not assigned_ids:
            tourneys = []
        else:
            id_placeholders = ",".join(["%s"] * len(assigned_ids))
            tourneys = query_db(
                f"""
                SELECT t.*, COUNT(tm.id) as registered_count
                FROM tournaments t
                LEFT JOIN teams tm ON t.id = tm.tournament_id
                WHERE t.id IN ({id_placeholders})
                GROUP BY t.id
                ORDER BY t.match_date DESC, t.id DESC
                """,
                tuple(assigned_ids)
            )

    can_create_tournaments = Admin.can_create_tournaments(admin_id, admin_role)
    return render_template("admin/tournaments.html", tournaments=tourneys, admin_role=admin_role, can_create_tournaments=can_create_tournaments)


@admin_bp.route("/tournaments/add", methods=["GET", "POST"])
@admin_required
def add_tournament():
    admin_role = session.get("admin_role", "admin")
    admin_id = session.get("admin_id")
    if admin_role != "superadmin" and not Admin.can_create_tournaments(admin_id, admin_role):
        flash("Access denied. You do not have permission to create tournaments.", "danger")
        return redirect(url_for("admin.tournaments"))

    allowed_games = Admin.get_allowed_games(admin_id, admin_role)
    if not allowed_games:
        flash("Access denied. You do not have permission to create tournaments for any game.", "danger")
        return redirect(url_for("admin.tournaments"))

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        game = request.form.get("game", "BGMI")
        description = request.form.get("description", "").strip()
        entry_fee = float(request.form.get("entry_fee", 0))
        prize_pool = float(request.form.get("prize_pool", 0))
        slots = int(request.form.get("slots", 20))
        match_format = int(request.form.get("match_format", 3))
        match_date = request.form.get("match_date")
        match_time = request.form.get("match_time")
        rules = request.form.get("rules", "")

        # Backend check for authorized game
        if not Admin.can_manage_game(admin_id, admin_role, game):
            flash(f"Access denied. You are not authorized to create tournaments for {game}.", "danger")
            return render_template("admin/add_tournament.html", allowed_games=allowed_games, form=request.form)

        # Validate match date/time is mandatory and not in the past
        from datetime import datetime
        if not match_date or not match_time:
            flash("Match date and time are required.", "danger")
            return render_template("admin/add_tournament.html", allowed_games=allowed_games, form=request.form)
        try:
            match_datetime = datetime.strptime(f"{match_date} {match_time}", "%Y-%m-%d %H:%M")
            if match_datetime < datetime.now():
                flash("Tournament schedule cannot be in the past. Please select a future date and time.", "danger")
                return render_template("admin/add_tournament.html", allowed_games=allowed_games, form=request.form)
        except ValueError:
            flash("Invalid date or time format.", "danger")
            return render_template("admin/add_tournament.html", allowed_games=allowed_games, form=request.form)

        # Validate default map if provided
        default_map = request.form.get("default_map", "").strip()
        if default_map:
            from utils.games import validate_game_map
            if not validate_game_map(game, default_map):
                flash(f"Invalid default map '{default_map}' for game {game}.", "danger")
                return render_template("admin/add_tournament.html", allowed_games=allowed_games, form=request.form)

        # Enforce game-wise squad slot limits
        from utils.games import apply_game_slot_capacity
        slots = apply_game_slot_capacity(game, slots)

        # 16:9 Fixed Ratio Banner Image Processing (Update 7.0)
        from utils.validation import process_and_save_tournament_banner
        banner_filename = "default_banner.jpg"
        cropped_banner_data = request.form.get("cropped_banner_data", "").strip()
        banner_file = request.files.get("banner")
        if cropped_banner_data or (banner_file and banner_file.filename):
            ok, b_name, b_err = process_and_save_tournament_banner(
                file_storage=banner_file,
                base64_data=cropped_banner_data,
                output_dir=Config.TOURNAMENT_UPLOAD_DIR
            )
            if ok:
                banner_filename = b_name
            else:
                flash(f"Banner image notice: {b_err}. Using default banner.", "warning")

        tourney_id = Tournament.create(
            title=title,
            game=game,
            description=description,
            banner_image=banner_filename,
            entry_fee=entry_fee,
            prize_pool=prize_pool,
            slots=slots,
            match_format=match_format,
            match_date=match_date,
            match_time=match_time,
            rules=rules
        )

        # Pre-create standard match records based on match format (e.g. 1 to 5 matches)
        default_map = request.form.get("default_map", "")
        map_pool = Config.GAME_MAPS.get(game, ["Erangel"])

        for m_num in range(1, match_format + 1):
            if m_num == 1 and default_map:
                map_name = default_map
            else:
                map_name = map_pool[(m_num - 1) % len(map_pool)]
            Match.create(tourney_id, m_num, map_name)

        if admin_role != "superadmin":
            from models import AdminAssignment
            current_assignments = AdminAssignment.get_assigned_tournament_ids(admin_id)
            if tourney_id not in current_assignments:
                current_assignments.append(tourney_id)
                AdminAssignment.assign_tournaments(admin_id, current_assignments)

        log_admin_activity("Create Tournament", "Tournaments", f"Created '{title}' ID {tourney_id}")
        flash(f"Tournament '{title}' created successfully with {match_format} match slots (Capacity: {slots} squads).", "success")
        return redirect(url_for("admin.tournaments"))

    return render_template("admin/add_tournament.html", allowed_games=allowed_games)


@admin_bp.route("/tournaments/<int:tourney_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_tournament(tourney_id):
    from models import AdminAssignment
    admin_role = session.get("admin_role", "admin")
    admin_id = session.get("admin_id")

    if not AdminAssignment.can_manage_tournament(admin_id, admin_role, tourney_id):
        flash("Access denied. You are not assigned to manage this tournament.", "danger")
        return redirect(url_for("admin.tournaments"))
    tourney = Tournament.get_by_id(tourney_id)
    if not tourney:
        flash("Tournament not found.", "danger")
        return redirect(url_for("admin.tournaments"))

    allowed_games = Admin.get_allowed_games(admin_id, admin_role)

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        game = request.form.get("game", "BGMI")
        description = request.form.get("description", "").strip()
        entry_fee = float(request.form.get("entry_fee", 0))
        prize_pool = float(request.form.get("prize_pool", 0))
        slots = int(request.form.get("slots", 20))
        match_format = int(request.form.get("match_format", 3))
        status = request.form.get("status", "Upcoming")
        match_date = request.form.get("match_date")
        match_time = request.form.get("match_time")
        rules = request.form.get("rules", "")

        # Backend check for authorized game
        if not Admin.can_manage_game(admin_id, admin_role, game):
            flash(f"Access denied. You are not authorized to manage tournaments for {game}.", "danger")
            return render_template("admin/edit_tournament.html", tournament=tourney, allowed_games=allowed_games, form=request.form)

        # Validate match date/time is not in the past for Upcoming/Ongoing tournaments
        from datetime import datetime
        if status in ("Upcoming", "Ongoing"):
            if not match_date or not match_time:
                flash("Match date and time are required for Upcoming/Ongoing tournaments.", "danger")
                return render_template("admin/edit_tournament.html", tournament=tourney, allowed_games=allowed_games, form=request.form)
            try:
                match_datetime = datetime.strptime(f"{match_date} {match_time}", "%Y-%m-%d %H:%M")
                if match_datetime < datetime.now():
                    flash("Tournament schedule cannot be in the past for Upcoming/Ongoing tournaments. Please select a future date and time.", "danger")
                    return render_template("admin/edit_tournament.html", tournament=tourney, allowed_games=allowed_games, form=request.form)
            except ValueError:
                flash("Invalid date or time format.", "danger")
                return render_template("admin/edit_tournament.html", tournament=tourney, allowed_games=allowed_games, form=request.form)

        # Validate default map if provided
        default_map = request.form.get("default_map", "").strip()
        if default_map:
            from utils.games import validate_game_map
            if not validate_game_map(game, default_map):
                flash(f"Invalid default map '{default_map}' for game {game}.", "danger")
                return render_template("admin/edit_tournament.html", tournament=tourney, allowed_games=allowed_games, form=request.form)

        # 16:9 Fixed Ratio Banner Image Processing (Update 7.0)
        from utils.validation import process_and_save_tournament_banner
        banner_filename = None
        cropped_banner_data = request.form.get("cropped_banner_data", "").strip()
        banner_file = request.files.get("banner")
        if cropped_banner_data or (banner_file and banner_file.filename):
            ok, b_name, b_err = process_and_save_tournament_banner(
                file_storage=banner_file,
                base64_data=cropped_banner_data,
                output_dir=Config.TOURNAMENT_UPLOAD_DIR
            )
            if ok:
                banner_filename = b_name
            else:
                flash(f"Banner notice: {b_err}", "warning")

        Tournament.update(
            tourney_id=tourney_id,
            title=title,
            game=game,
            description=description,
            banner_image=banner_filename,
            entry_fee=entry_fee,
            prize_pool=prize_pool,
            slots=slots,
            match_format=match_format,
            status=status,
            match_date=match_date,
            match_time=match_time,
            rules=rules
        )

        log_admin_activity("Edit Tournament", "Tournaments", f"Updated Tournament #{tourney_id}")
        flash(f"Tournament #{tourney_id} updated successfully.", "success")
        return redirect(url_for("admin.tournaments"))

    return render_template("admin/edit_tournament.html", tournament=tourney, allowed_games=allowed_games)


@admin_bp.route("/tournaments/<int:tourney_id>/delete", methods=["POST"])
@admin_required
def delete_tournament(tourney_id):
    admin_role = session.get("admin_role", "admin")
    if admin_role != "superadmin":
        flash("Access denied. Only Super Administrators can delete tournaments.", "danger")
        return redirect(url_for("admin.tournaments"))
    Tournament.delete(tourney_id)
    log_admin_activity("Delete Tournament", "Tournaments", f"Deleted Tournament #{tourney_id}")
    flash(f"Tournament #{tourney_id} has been deleted.", "info")
    return redirect(url_for("admin.tournaments"))


@admin_bp.route("/tournaments/<int:tourney_id>/send-credentials", methods=["POST"])
@admin_required
def send_credentials(tourney_id):
    from models import AdminAssignment
    admin_role = session.get("admin_role", "admin")
    admin_id = session.get("admin_id")

    if not AdminAssignment.can_manage_tournament(admin_id, admin_role, tourney_id):
        if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
            return jsonify({"success": False, "message": "Access denied. Not assigned to this tournament."}), 403
        flash("Access denied. You are not assigned to manage this tournament.", "danger")
        return redirect(url_for("admin.tournaments"))
    room_id = request.form.get("room_id", "").strip()
    room_password = request.form.get("room_password", "").strip()
    lead_minutes = int(request.form.get("release_lead_minutes", 15))
    action_type = request.form.get("action_type", "save")  # 'save' (scheduled) or 'send_now' (immediate manual dispatch)
    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json

    if not room_id or not room_password:
        if is_ajax:
            return jsonify({"success": False, "message": "Both Room ID and Room Password are required."}), 400
        flash("Both Room ID and Room Password are required.", "danger")
        return redirect(url_for("admin.tournaments"))

    from utils.scheduler import dispatch_tournament_room_credentials, parse_tournament_match_datetime
    from datetime import datetime, timedelta

    tourney = Tournament.get_by_id(tourney_id)
    if not tourney:
        if is_ajax:
            return jsonify({"success": False, "message": "Tournament not found."}), 404
        flash("Tournament not found.", "danger")
        return redirect(url_for("admin.tournaments"))

    match_dt = parse_tournament_match_datetime(tourney.get("match_date"), tourney.get("match_time"))
    
    # Determine initial status
    now = datetime.now()
    initial_status = "Scheduled"
    if match_dt:
        release_dt = match_dt - timedelta(minutes=lead_minutes)
        if now >= release_dt:
            initial_status = "Released"

    Tournament.update_room_credentials(tourney_id, room_id, room_password, lead_minutes, initial_status)

    if action_type == "send_now":
        summary = dispatch_tournament_room_credentials(tourney_id, is_manual_override=True)
        log_admin_activity("Manual Dispatch Credentials", "Tournaments", f"Dispatched Tourney #{tourney_id} to {summary['sent_count']} teams")
        
        if summary["errors"]:
            error_detail = "; ".join(summary["errors"][:3])  # Show first 3 errors
            msg = f"Dispatch completed: {summary['sent_count']} sent, {summary['failed_count']} failed. Errors: {error_detail}"
            flash(msg, "warning")
        else:
            msg = f"Room credentials saved and dispatched immediately to {summary['sent_count']} team captains ({summary['failed_count']} failed)."
            flash(msg, "success")
        
        actual_release_status = "Released" if summary["sent_count"] > 0 else ("Failed" if summary["failed_count"] > 0 else "Scheduled")
        if is_ajax:
            return jsonify({
                "success": summary["sent_count"] > 0 or summary["total_teams"] == 0,
                "message": msg,
                "room_release_status": actual_release_status,
                "room_id": room_id,
                "room_password": room_password,
                "sent_count": summary["sent_count"],
                "failed_count": summary["failed_count"],
                "errors": summary["errors"]
            })
    else:
        log_admin_activity("Schedule Room Credentials", "Tournaments", f"Configured credentials for Tourney #{tourney_id} (Lead time: {lead_minutes}m)")
        msg = f"Room credentials saved securely. Scheduled to automatically broadcast {lead_minutes} minutes before match start."
        if is_ajax:
            return jsonify({
                "success": True,
                "message": msg,
                "room_release_status": initial_status,
                "room_id": room_id,
                "room_password": room_password
            })
        flash(msg, "info")

    return redirect(url_for("admin.tournaments"))


@admin_bp.route("/tournaments/<int:tourney_id>/resend-credentials", methods=["POST"])
@admin_required
def resend_credentials(tourney_id):
    from utils.scheduler import dispatch_tournament_room_credentials
    summary = dispatch_tournament_room_credentials(tourney_id, is_manual_override=True)
    log_admin_activity("Resend Room Credentials", "Tournaments", f"Resent Tourney #{tourney_id} to {summary['sent_count']} teams")
    msg = f"Credentials resent to registered captains: {summary['sent_count']} dispatched, {summary['failed_count']} failed."
    if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
        return jsonify({"success": True, "message": msg, "sent_count": summary['sent_count'], "failed_count": summary['failed_count']})
    flash(msg, "info")
    return redirect(url_for("admin.tournaments"))


@admin_bp.route("/tournaments/<int:tourney_id>/email-logs")
@admin_required
def tournament_email_logs(tourney_id):
    logs = query_db(
        "SELECT * FROM email_logs WHERE tournament_id = %s ORDER BY id DESC LIMIT 50",
        (tourney_id,)
    )
    return jsonify({"success": True, "logs": logs})


@admin_bp.route("/matches/<int:match_id>/update-status", methods=["POST"])
@admin_required
def update_match_status(match_id):
    new_status = request.form.get("status", "Scheduled")
    tourney_id = request.form.get("tournament_id", type=int)

    execute_db("UPDATE matches SET status = %s WHERE id = %s", (new_status, match_id))
    log_admin_activity("Update Match Status", "Matches", f"Match #{match_id} status updated to {new_status}")

    if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
        return jsonify({"success": True, "message": f"Match #{match_id} status updated to '{new_status}'.", "status": new_status})

    flash(f"Match #{match_id} status updated to '{new_status}'.", "success")
    return redirect(url_for("admin.matches", tournament_id=tourney_id))


@admin_bp.route("/matches/<int:match_id>/update-schedule", methods=["POST"])
@admin_required
def update_match_schedule(match_id):
    from models import AdminAssignment
    admin_role = session.get("admin_role", "admin")
    admin_id = session.get("admin_id")

    match = Match.get_by_id(match_id)
    if not match:
        if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
            return jsonify({"success": False, "message": "Match not found."}), 404
        flash("Match not found.", "danger")
        return redirect(url_for("admin.matches"))

    if not AdminAssignment.can_manage_tournament(admin_id, admin_role, match["tournament_id"]):
        if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
            return jsonify({"success": False, "message": "Access denied. Not assigned to this tournament."}), 403
        flash("Access denied. You are not assigned to manage this tournament.", "danger")
        return redirect(url_for("admin.matches", tournament_id=match["tournament_id"]))
    room_id = request.form.get("room_id", "").strip()
    room_password = request.form.get("room_password", "").strip()
    match_date = request.form.get("match_date")
    match_time = request.form.get("match_time")
    release_lead_minutes = int(request.form.get("release_lead_minutes", 15))
    action_type = request.form.get("action_type", "save")
    tourney_id = request.form.get("tournament_id", type=int)

    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json

    if not room_id or not room_password:
        if is_ajax:
            return jsonify({"success": False, "message": "Both Room ID and Room Password are required."}), 400
        flash("Both Room ID and Room Password are required.", "danger")
        return redirect(url_for("admin.matches", tournament_id=tourney_id))

    match = Match.get_by_id(match_id)
    if not match:
        if is_ajax:
            return jsonify({"success": False, "message": "Match not found."}), 404
        flash("Match not found.", "danger")
        return redirect(url_for("admin.matches", tournament_id=tourney_id))

    tourney = Tournament.get_by_id(tourney_id or match.get("tournament_id"))
    game = tourney.get("game") if tourney else "BGMI"

    map_name = request.form.get("map_name", "").strip() or match.get("map_name")
    if map_name:
        from utils.games import validate_game_map
        if not validate_game_map(game, map_name):
            if is_ajax:
                return jsonify({"success": False, "message": f"Invalid map '{map_name}' for game {game}."}), 400
            flash(f"Invalid map '{map_name}' for game {game}.", "danger")
            return redirect(url_for("admin.matches", tournament_id=tourney_id))

    # Validate future schedule if rescheduling and match is not Completed or Cancelled
    match_status = match.get("status") or "Scheduled"
    if match_status not in ("Completed", "Cancelled") and match_date and match_time:
        from datetime import datetime
        try:
            match_datetime = datetime.strptime(f"{match_date} {match_time}", "%Y-%m-%d %H:%M")
            if match_datetime < datetime.now():
                if is_ajax:
                    return jsonify({"success": False, "message": "Match schedule cannot be in the past. Please select a future date and time."}), 400
                flash("Match schedule cannot be in the past. Please select a future date and time.", "danger")
                return redirect(url_for("admin.matches", tournament_id=tourney_id))
        except ValueError:
            if is_ajax:
                return jsonify({"success": False, "message": "Invalid date or time format."}), 400
            flash("Invalid date or time format.", "danger")
            return redirect(url_for("admin.matches", tournament_id=tourney_id))

    # Formulate match_time datetime string if date/time provided
    combined_time = f"{match_date} {match_time}" if (match_date and match_time) else (match_time or match.get("match_time"))

    # Update match schedule and credentials
    Match.update_schedule(
        match_id=match_id,
        map_name=map_name,
        match_time=combined_time,
        room_id=room_id,
        room_password=room_password,
        release_lead_minutes=release_lead_minutes,
        room_release_status="Scheduled",
        match_status=match_status
    )

    log_admin_activity("Update Match Schedule", "Matches", f"Updated Match #{match_id} with room credentials")

    if action_type == "send_now":
        from utils.scheduler import dispatch_match_room_credentials
        summary = dispatch_match_room_credentials(match_id, is_manual_override=True)
        msg = f"Room credentials saved and dispatched immediately to {summary['sent_count']} teams ({summary['failed_count']} failed)."
        if is_ajax:
            return jsonify({"success": True, "message": msg, "summary": summary})
        flash(msg, "success")
    else:
        msg = f"Room credentials saved. Scheduled to auto-release {release_lead_minutes} minutes before match."
        if is_ajax:
            return jsonify({"success": True, "message": msg})
        flash(msg, "info")

    return redirect(url_for("admin.matches", tournament_id=tourney_id))


@admin_bp.route("/teams")
@admin_bp.route("/tournaments/<int:tourney_id>/teams")
@admin_required
def teams(tourney_id=None):
    from models import AdminAssignment, Tournament
    admin_role = session.get("admin_role", "admin")
    admin_id = session.get("admin_id")

    selected_tourney_id = tourney_id or request.args.get("tournament_id", type=int)

    if selected_tourney_id and not AdminAssignment.can_manage_tournament(admin_id, admin_role, selected_tourney_id):
        flash("Access denied. You are not assigned to manage this tournament.", "danger")
        return redirect(url_for("admin.teams"))

    if admin_role == "superadmin":
        tournaments_list = Tournament.get_all()
    else:
        tournaments_list = AdminAssignment.get_assigned_tournaments(admin_id)

    query = """
        SELECT t.*, tour.title as tournament_title, tour.game as tournament_game
        FROM teams t
        JOIN tournaments tour ON t.tournament_id = tour.id
        WHERE 1=1
    """
    params = []

    if selected_tourney_id:
        query += " AND t.tournament_id = %s"
        params.append(selected_tourney_id)
    elif admin_role != "superadmin":
        assigned_ids = AdminAssignment.get_assigned_tournament_ids(admin_id)
        if not assigned_ids:
            return render_template("admin/teams.html", teams=[], tournaments=tournaments_list, selected_tourney_id=selected_tourney_id)
        id_placeholders = ",".join(["%s"] * len(assigned_ids))
        query += f" AND t.tournament_id IN ({id_placeholders})"
        params.extend(assigned_ids)

    query += " ORDER BY t.id DESC"
    all_teams = query_db(query, tuple(params))
    return render_template("admin/teams.html", teams=all_teams, tournaments=tournaments_list, selected_tourney_id=selected_tourney_id)


@admin_bp.route("/teams/<int:team_id>/delete", methods=["POST"])
@admin_required
def delete_registered_team(team_id):
    from models import AdminAssignment, Team
    admin_role = session.get("admin_role", "admin")
    admin_id = session.get("admin_id")

    team = Team.get_by_id(team_id)
    if not team:
        flash("Team registration record not found.", "danger")
        return redirect(url_for("admin.teams"))

    tournament_id = team.get("tournament_id")
    if not AdminAssignment.can_manage_tournament(admin_id, admin_role, tournament_id):
        flash("Access denied. You do not have permission to remove teams from this tournament.", "danger")
        return redirect(url_for("admin.teams"))

    team_name = team.get("team_name")
    Team.delete_tournament_registration(team_id, tournament_id)
    log_admin_activity("Remove Registered Team", "Teams", f"Removed squad '{team_name}' (ID {team_id}) from Tournament #{tournament_id}")
    flash(f"Team '{team_name}' has been successfully removed from tournament registration.", "success")
    return redirect(request.referrer or url_for("admin.teams", tournament_id=tournament_id))


@admin_bp.route("/matches")
@admin_required
def matches():
    from models import AdminAssignment
    admin_role = session.get("admin_role", "admin")
    admin_id = session.get("admin_id")

    if admin_role == "superadmin":
        tournaments_list = Tournament.get_all()
    else:
        tournaments_list = AdminAssignment.get_assigned_tournaments(admin_id)

    selected_tourney_id = request.args.get("tournament_id", type=int)
    if selected_tourney_id and not AdminAssignment.can_manage_tournament(admin_id, admin_role, selected_tourney_id):
        flash("Access denied. You are not assigned to manage this tournament.", "danger")
        return redirect(url_for("admin.dashboard"))

    status_filter = request.args.get("status", "All")
    game_filter = request.args.get("game", "All")

    query = """
        SELECT m.*, tour.title as tournament_title, tour.game as tournament_game,
               tour.match_date, tour.match_time, tour.room_release_status,
               (SELECT COUNT(ms.id) FROM match_scores ms WHERE ms.match_id = m.id) as score_count
        FROM matches m
        JOIN tournaments tour ON m.tournament_id = tour.id
        WHERE 1=1
    """
    params = []

    if selected_tourney_id:
        query += " AND m.tournament_id = %s"
        params.append(selected_tourney_id)
    elif admin_role != "superadmin":
        assigned_ids = AdminAssignment.get_assigned_tournament_ids(admin_id)
        if not assigned_ids:
            assigned_ids = [-1]
        id_placeholders = ",".join(["%s"] * len(assigned_ids))
        query += f" AND m.tournament_id IN ({id_placeholders})"
        params.extend(assigned_ids)

    if game_filter and game_filter != "All":
        query += " AND tour.game = %s"
        params.append(game_filter)

    if status_filter == "Today":
        query += " AND tour.match_date = CURDATE()"
    elif status_filter == "Live":
        query += " AND m.status = 'Live'"
    elif status_filter == "Completed":
        query += " AND m.status = 'Completed'"
    elif status_filter == "Pending Results":
        query += " AND (SELECT COUNT(ms.id) FROM match_scores ms WHERE ms.match_id = m.id) = 0"
    elif status_filter and status_filter != "All":
        query += " AND m.status = %s"
        params.append(status_filter)

    query += " ORDER BY tour.match_date DESC, m.match_number ASC LIMIT 100"
    matches_list = query_db(query, tuple(params))

    registered_teams = Team.get_by_tournament(selected_tourney_id) if selected_tourney_id else []

    return render_template(
        "admin/matches.html",
        tournaments=tournaments_list,
        selected_tourney_id=selected_tourney_id,
        status_filter=status_filter,
        game_filter=game_filter,
        matches=matches_list,
        teams=registered_teams
    )


@admin_bp.route("/leaderboard")
@admin_required
def leaderboard():
    from models import AdminAssignment
    admin_role = session.get("admin_role", "admin")
    admin_id = session.get("admin_id")

    if admin_role == "superadmin":
        tournaments_list = Tournament.get_all()
    else:
        tournaments_list = AdminAssignment.get_assigned_tournaments(admin_id)

    selected_tourney_id = request.args.get("tournament_id", type=int)
    if not selected_tourney_id and tournaments_list:
        selected_tourney_id = tournaments_list[0]["id"]

    if selected_tourney_id and not AdminAssignment.can_manage_tournament(admin_id, admin_role, selected_tourney_id):
        flash("Access denied. You are not assigned to manage this tournament.", "danger")
        return redirect(url_for("admin.dashboard"))

    standings = Leaderboard.get_for_tournament(selected_tourney_id) if selected_tourney_id else []
    active_tournament = Tournament.get_by_id(selected_tourney_id) if selected_tourney_id else None

    matches = query_db(
        """
        SELECT m.*, 
               (SELECT COUNT(ms.id) FROM match_scores ms WHERE ms.match_id = m.id) as score_count
        FROM matches m
        WHERE m.tournament_id = %s
        ORDER BY m.match_number ASC
        """,
        (selected_tourney_id,)
    ) if selected_tourney_id else []

    total_scores_count = sum(m.get("score_count", 0) for m in matches)

    return render_template(
        "admin/leaderboard.html",
        tournaments=tournaments_list,
        selected_tourney_id=selected_tourney_id,
        active_tournament=active_tournament,
        standings=standings,
        matches=matches,
        total_scores_count=total_scores_count
    )


@admin_bp.route("/matches/<int:match_id>/delete-scoreboard", methods=["POST"])
@admin_required
def delete_match_scoreboard(match_id):
    from models import AdminAssignment
    admin_role = session.get("admin_role", "admin")
    admin_id = session.get("admin_id")

    match = Match.get_by_id(match_id)
    if not match:
        if request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"success": False, "message": "Match not found."}), 404
        flash("Match not found.", "danger")
        return redirect(url_for("admin.matches"))

    tournament_id = match["tournament_id"]

    # Authorization enforcement: Super Admin or assigned admin
    if not AdminAssignment.can_manage_tournament(admin_id, admin_role, tournament_id):
        if request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"success": False, "message": "Access denied. You do not have permission to manage scoreboards for this tournament."}), 403
        flash("Access denied. You do not have permission to delete scoreboards for this tournament.", "danger")
        return redirect(url_for("admin.matches"))

    tourney = Tournament.get_by_id(tournament_id)
    tourney_title = tourney["title"] if tourney else f"Tournament #{tournament_id}"

    result = Scoreboard.delete_match_scoreboard(match_id, tournament_id)

    if result.get("success"):
        log_admin_activity(
            admin_id,
            "DELETE_SCOREBOARD",
            f"Removed scoreboard for Match #{match_id} (Round {match.get('match_number')}) in tournament '{tourney_title}' ({result.get('deleted_scores_count', 0)} scores deleted)."
        )
        msg = f"Scoreboard for Round {match.get('match_number')} ({tourney_title}) successfully deleted. Leaderboard recalculated."
        if request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({
                "success": True,
                "message": msg,
                "deleted_scores_count": result.get("deleted_scores_count", 0),
                "match_id": match_id,
                "tournament_id": tournament_id
            })
        flash(msg, "success")
    else:
        err_msg = f"Failed to delete scoreboard: {result.get('error', 'Unknown error')}"
        if request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"success": False, "message": err_msg}), 500
        flash(err_msg, "danger")

    return redirect(request.referrer or url_for("admin.matches", tournament_id=tournament_id))


@admin_bp.route("/tournaments/<int:tournament_id>/delete-scoreboard", methods=["POST"])
@admin_required
def delete_tournament_scoreboard(tournament_id):
    from models import AdminAssignment
    admin_role = session.get("admin_role", "admin")
    admin_id = session.get("admin_id")

    tourney = Tournament.get_by_id(tournament_id)
    if not tourney:
        if request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"success": False, "message": "Tournament not found."}), 404
        flash("Tournament not found.", "danger")
        return redirect(url_for("admin.leaderboard"))

    # Authorization enforcement: Super Admin or assigned admin
    if not AdminAssignment.can_manage_tournament(admin_id, admin_role, tournament_id):
        if request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"success": False, "message": "Access denied. You do not have permission to manage scoreboards for this tournament."}), 403
        flash("Access denied. You do not have permission to delete scoreboards for this tournament.", "danger")
        return redirect(url_for("admin.leaderboard"))

    result = Scoreboard.delete_tournament_scoreboard(tournament_id)

    if result.get("success"):
        log_admin_activity(
            admin_id,
            "CLEAR_TOURNAMENT_SCOREBOARD",
            f"Cleared all match scores and leaderboard standings for tournament '{tourney['title']}' ({result.get('deleted_scores_count', 0)} scores deleted)."
        )
        msg = f"All scoreboards and standings for tournament '{tourney['title']}' have been safely cleared."
        if request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({
                "success": True,
                "message": msg,
                "deleted_scores_count": result.get("deleted_scores_count", 0),
                "tournament_id": tournament_id
            })
        flash(msg, "success")
    else:
        err_msg = f"Failed to clear tournament scoreboards: {result.get('error', 'Unknown error')}"
        if request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"success": False, "message": err_msg}), 500
        flash(err_msg, "danger")

    return redirect(request.referrer or url_for("admin.leaderboard", tournament_id=tournament_id))



@admin_bp.route("/analytics")
@admin_required
def analytics():
    game_breakdown = query_db("SELECT game, COUNT(id) as count FROM tournaments GROUP BY game")
    return render_template("admin/analytics.html", game_breakdown=game_breakdown)


@admin_bp.route("/logs")
@admin_required
def logs():
    activity_logs = query_db("SELECT * FROM activity_logs ORDER BY id DESC LIMIT 150")
    return render_template("admin/logs.html", logs=activity_logs)


@admin_bp.route("/settings")
@admin_required
def settings():
    return render_template("admin/settings.html")


# ==============================================================================
# ARENAX UPDATE 4.0: SUPER ADMIN ADMINISTRATOR MANAGEMENT & NEWS MANAGEMENT
# ==============================================================================

@admin_bp.route("/administrators")
@admin_required
def list_administrators():
    from utils.helper import superadmin_required
    admin_role = session.get("admin_role", "admin")
    if admin_role != "superadmin":
        flash("Access denied. Administrator Management requires Super Admin role.", "danger")
        return redirect(url_for("admin.dashboard"))

    admins_list = Admin.get_all()
    all_tournaments = Tournament.get_all()

    return render_template(
        "admin/administrators.html",
        admins=admins_list,
        tournaments=all_tournaments
    )


@admin_bp.route("/administrators/create", methods=["POST"])
@admin_required
def create_administrator():
    admin_role = session.get("admin_role", "admin")
    if admin_role != "superadmin":
        flash("Access denied. Only Super Administrators can create Admin accounts.", "danger")
        return redirect(url_for("admin.dashboard"))

    username = request.form.get("username", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    role = request.form.get("role", "admin")
    assigned_tournaments = request.form.getlist("tournaments[]")

    if not username or not email or not password:
        flash("Username, email, and password are required.", "danger")
        return redirect(url_for("admin.list_administrators"))

    from utils.validation import validate_email, validate_password_strength
    if not validate_email(email):
        flash("Please provide a valid administrator email address.", "danger")
        return redirect(url_for("admin.list_administrators"))

    valid_pwd, msg = validate_password_strength(password)
    if not valid_pwd:
        flash(msg, "danger")
        return redirect(url_for("admin.list_administrators"))

    existing = Admin.get_by_email_or_username(email) or Admin.get_by_email_or_username(username)
    if existing:
        flash("An administrator with this email or username already exists.", "danger")
        return redirect(url_for("admin.list_administrators"))

    allowed_games = request.form.getlist("allowed_games")
    if role == "superadmin":
        allowed_games = ["BGMI", "Free Fire", "Call of Duty: Mobile"]
    elif not allowed_games:
        flash("Please select at least one allowed game for the administrator.", "danger")
        return redirect(url_for("admin.list_administrators"))

    can_create = 1 if (request.form.get("can_create_tournaments") == "1" or allowed_games) else 0

    new_admin_id = Admin.create(
        username, email, password,
        role=role,
        can_create_tournaments=can_create,
        allowed_games=allowed_games
    )
    if role != "superadmin" and assigned_tournaments:
        from models import AdminAssignment, SupportTicket
        AdminAssignment.assign_tournaments(new_admin_id, assigned_tournaments)
        SupportTicket.sync_tournament_assignments(assigned_tournaments, changed_by_admin_id=session.get("admin_id"))

    log_admin_activity("Create Admin Account", "Admin Management", f"Created admin {username} (ID {new_admin_id}, Role: {role}, Games: {allowed_games})")
    flash(f"Administrator account '{username}' created successfully.", "success")
    return redirect(url_for("admin.list_administrators"))


@admin_bp.route("/administrators/<int:admin_id>/edit-assignments", methods=["POST"])
@admin_required
def edit_administrator_assignments(admin_id):
    admin_role = session.get("admin_role", "admin")
    if admin_role != "superadmin":
        flash("Access denied. Only Super Administrators can modify tournament assignments.", "danger")
        return redirect(url_for("admin.dashboard"))

    target_admin = Admin.get_by_id(admin_id)
    if not target_admin:
        flash("Administrator not found.", "danger")
        return redirect(url_for("admin.list_administrators"))

    if target_admin.get("status") != "active":
        flash(f"Cannot assign tournaments to deactivated administrator '{target_admin['username']}'. Activate the account first.", "warning")
        return redirect(url_for("admin.list_administrators"))

    assigned_tournaments = request.form.getlist("tournaments[]")
    allowed_games = request.form.getlist("allowed_games")
    if target_admin.get("role") == "superadmin":
        allowed_games = ["BGMI", "Free Fire", "Call of Duty: Mobile"]
    can_create = 1 if (request.form.get("can_create_tournaments") == "1" or allowed_games) else 0

    Admin.update_permissions(admin_id, can_create_tournaments=can_create, allowed_games=allowed_games)
    from models import AdminAssignment, SupportTicket
    old_t_ids = AdminAssignment.get_assigned_tournament_ids(admin_id)
    AdminAssignment.assign_tournaments(admin_id, assigned_tournaments)
    SupportTicket.sync_tournament_assignments(
        list(set(old_t_ids) | set(int(x) for x in assigned_tournaments if str(x).isdigit())),
        changed_by_admin_id=session.get("admin_id"),
    )

    log_admin_activity("Update Admin Assignments", "Admin Management", f"Updated assignments for Admin #{admin_id}: games={allowed_games}, tournaments={assigned_tournaments}")
    flash(f"Tournament assignments for administrator '{target_admin['username']}' updated successfully.", "success")
    return redirect(url_for("admin.list_administrators"))


@admin_bp.route("/administrators/<int:admin_id>/toggle-status", methods=["POST"])
@admin_required
def toggle_admin_status(admin_id):
    admin_role = session.get("admin_role", "admin")
    current_admin_id = session.get("admin_id")

    if admin_role != "superadmin":
        flash("Access denied. Only Super Administrators can activate/deactivate accounts.", "danger")
        return redirect(url_for("admin.dashboard"))

    if admin_id == current_admin_id:
        flash("You cannot deactivate your own Super Admin account.", "danger")
        return redirect(url_for("admin.list_administrators"))

    target_admin = Admin.get_by_id(admin_id)
    if target_admin:
        new_status = "inactive" if target_admin.get("status") == "active" else "active"
        Admin.update_status(admin_id, new_status)
        from models import SupportTicket
        rows = query_db("SELECT tournament_id FROM admin_tournament_assignments WHERE admin_id = %s", (admin_id,)) or []
        SupportTicket.sync_tournament_assignments([r["tournament_id"] for r in rows], changed_by_admin_id=current_admin_id)
        log_admin_activity("Toggle Admin Status", "Admin Management", f"Admin #{admin_id} status set to {new_status}")
        flash(f"Administrator account '{target_admin['username']}' is now {new_status}.", "info")
    return redirect(url_for("admin.list_administrators"))


# ==============================================================================
# NEWS MANAGEMENT (SUPER ADMIN)
# ==============================================================================

@admin_bp.route("/news")
@admin_required
def list_news():
    from models import News
    news_items = News.get_all(only_published=False)
    return render_template("admin/news.html", news_list=news_items)


@admin_bp.route("/news/add", methods=["POST"])
@admin_required
def add_news():
    admin_role = session.get("admin_role", "admin")
    if admin_role != "superadmin":
        flash("Access denied. Only Super Administrators can manage platform news.", "danger")
        return redirect(url_for("admin.list_news"))

    title = request.form.get("title", "").strip()
    category = request.form.get("category", "Tournament").strip()
    summary = request.form.get("summary", "").strip()
    content = request.form.get("content", "").strip()
    is_published = 1 if request.form.get("is_published") == "1" else 0

    if not title or not content:
        flash("Title and Content are required for news articles.", "danger")
        return redirect(url_for("admin.list_news"))

    image_filename = "default_news.jpg"
    if "image" in request.files:
        file = request.files["image"]
        if file and file.filename != "":
            if not allowed_file(file.filename):
                flash("Invalid image format. Allowed: PNG, JPG, JPEG, WEBP.", "danger")
                return redirect(url_for("admin.list_news"))
            os.makedirs(Config.TOURNAMENT_UPLOAD_DIR, exist_ok=True)
            image_filename = sanitize_filename_secure(file.filename, prefix="news")
            file.save(os.path.join(Config.TOURNAMENT_UPLOAD_DIR, image_filename))

    from models import News
    news_id = News.create(
        title=title,
        summary=summary,
        content=content,
        category=category,
        image=image_filename,
        is_published=is_published,
        author_name="ArenaX Official Org"
    )
    log_admin_activity("Create News Article", "News", f"Created news '{title}' ID {news_id}")
    flash(f"News article '{title}' created successfully.", "success")
    return redirect(url_for("admin.list_news"))


@admin_bp.route("/news/<int:news_id>/edit", methods=["POST"])
@admin_required
def edit_news(news_id):
    admin_role = session.get("admin_role", "admin")
    if admin_role != "superadmin":
        flash("Access denied. Only Super Administrators can edit news.", "danger")
        return redirect(url_for("admin.list_news"))

    title = request.form.get("title", "").strip()
    category = request.form.get("category", "Tournament").strip()
    summary = request.form.get("summary", "").strip()
    content = request.form.get("content", "").strip()
    is_published = 1 if request.form.get("is_published") == "1" else 0

    if not title or not content:
        flash("Title and Content are required.", "danger")
        return redirect(url_for("admin.list_news"))

    image_filename = None
    if "image" in request.files:
        file = request.files["image"]
        if file and file.filename != "":
            if not allowed_file(file.filename):
                flash("Invalid image format. Allowed: PNG, JPG, JPEG, WEBP.", "danger")
                return redirect(url_for("admin.list_news"))
            os.makedirs(Config.TOURNAMENT_UPLOAD_DIR, exist_ok=True)
            image_filename = sanitize_filename_secure(file.filename, prefix="news")
            file.save(os.path.join(Config.TOURNAMENT_UPLOAD_DIR, image_filename))

    from models import News
    News.update(
        news_id=news_id,
        title=title,
        summary=summary,
        content=content,
        category=category,
        image=image_filename,
        is_published=is_published
    )
    log_admin_activity("Edit News Article", "News", f"Updated news ID {news_id}")
    flash(f"News article '{title}' updated successfully.", "success")
    return redirect(url_for("admin.list_news"))


@admin_bp.route("/news/<int:news_id>/delete", methods=["POST"])
@admin_required
def delete_news(news_id):
    admin_role = session.get("admin_role", "admin")
    if admin_role != "superadmin":
        flash("Access denied. Only Super Administrators can delete news.", "danger")
        return redirect(url_for("admin.list_news"))

    from models import News
    News.delete(news_id)
    log_admin_activity("Delete News Article", "News", f"Deleted news ID {news_id}")
    flash("News article deleted.", "info")
    return redirect(url_for("admin.list_news"))


# ==============================================================================
# FEATURED TITLES GAME BANNER MANAGEMENT (SUPER ADMIN)
# ==============================================================================

@admin_bp.route("/game-banners", methods=["GET", "POST"])
@admin_required
def game_banners():
    if session.get("admin_role", "admin") != "superadmin":
        flash("Access denied. Only Super Administrators can manage Featured Title banners.", "danger")
        return redirect(url_for("admin.dashboard"))

    from models import GameBanner

    if request.method == "POST":
        game_key = request.form.get("game_key", "").strip()
        action = request.form.get("action", "update").strip()

        if game_key not in GameBanner.DEFAULT_BANNERS:
            flash("Invalid game selection.", "danger")
            return redirect(url_for("admin.game_banners"))

        if action == "reset":
            GameBanner.reset_banner(game_key)
            log_admin_activity("Reset Game Banner", "GameBanner", f"Reset home banner for {game_key} to default")
            flash(f"Reset {game_key} cover banner to default.", "info")
            return redirect(url_for("admin.game_banners"))

        cropped_banner_data = request.form.get("cropped_banner_data", "").strip()
        banner_file = request.files.get("banner")

        if not cropped_banner_data and (not banner_file or not banner_file.filename):
            flash(f"Please select and crop a banner image for {game_key}.", "warning")
            return redirect(url_for("admin.game_banners"))

        from utils.validation import process_and_save_tournament_banner
        ok, b_name, b_err = process_and_save_tournament_banner(
            file_storage=banner_file,
            base64_data=cropped_banner_data,
            output_dir=Config.TOURNAMENT_UPLOAD_DIR,
        )
        if not ok:
            flash(f"Banner upload failed for {game_key}: {b_err}", "danger")
            return redirect(url_for("admin.game_banners"))

        GameBanner.set_banner(game_key, b_name, session.get("admin_id"))
        log_admin_activity("Update Game Banner", "GameBanner", f"Updated home banner for {game_key} -> {b_name}")
        flash(f"Updated Featured Title banner for {game_key} successfully.", "success")
        return redirect(url_for("admin.game_banners"))

    banners = GameBanner.get_all_details()
    return render_template("admin/game_banners.html", game_banners=banners)


# ==============================================================================
# SUPPORT & DISPUTE MANAGEMENT (ADMIN) — PART 3
# ==============================================================================

@admin_bp.route("/support", methods=["GET"])
@admin_required
def support_tickets():
    from models import SupportTicket, AdminAssignment

    admin_id = session.get("admin_id")
    admin_role = session.get("admin_role", "admin")

    search = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    status = request.args.get("status", "").strip()
    assignment_status = request.args.get("assignment_status", "").strip()
    assigned_admin_id = request.args.get("assigned_admin_id", type=int)
    tournament_id = request.args.get("tournament_id", type=int)
    date_from = request.args.get("date_from", "").strip() or None
    date_to = request.args.get("date_to", "").strip() or None
    sort = request.args.get("sort", "newest").strip().lower()
    if sort not in ("newest", "oldest"):
        sort = "newest"

    stats = SupportTicket.get_stats(admin_id=admin_id, admin_role=admin_role)
    tickets = SupportTicket.get_all_admin(
        status=status or None,
        category=category or None,
        tournament_id=tournament_id,
        search=search or None,
        sort=sort,
        admin_id=admin_id,
        admin_role=admin_role,
        assignment_status=assignment_status or None,
        date_from=date_from,
        date_to=date_to,
        assigned_admin_id=assigned_admin_id if admin_role == "superadmin" else None,
    )
    tournaments = Tournament.get_all() if admin_role == "superadmin" else AdminAssignment.get_assigned_tournaments(admin_id)
    all_admins = [a for a in Admin.get_all() if a.get("status") == "active"] if admin_role == "superadmin" else []

    return render_template(
        "admin/support.html",
        stats=stats,
        tickets=tickets,
        categories=SupportTicket.CATEGORIES,
        statuses=SupportTicket.DISPLAY_STATUSES,
        tournaments=tournaments,
        all_admins=all_admins,
        filters={
            "q": search,
            "category": category,
            "status": status,
            "assignment_status": assignment_status,
            "assigned_admin_id": assigned_admin_id,
            "tournament_id": tournament_id,
            "date_from": date_from or "",
            "date_to": date_to or "",
            "sort": sort,
        },
    )


@admin_bp.route("/support/<int:ticket_id>", methods=["GET"])
@admin_required
def support_ticket_detail(ticket_id):
    from models import SupportTicket

    admin_id = session.get("admin_id")
    admin_role = session.get("admin_role", "admin")
    ticket = SupportTicket.get_by_id(ticket_id)
    if not ticket:
        flash("Support ticket not found.", "danger")
        return redirect(url_for("admin.support_tickets"))
    if not SupportTicket.can_admin_access(admin_id, admin_role, ticket):
        flash("Access denied. You can only view tickets assigned to your tournaments.", "danger")
        return redirect(url_for("admin.support_tickets"))

    history = SupportTicket.get_history(ticket_id)
    active_admins = Admin.get_all() if admin_role == "superadmin" else []
    return render_template(
        "admin/support_details.html",
        ticket=ticket,
        statuses=SupportTicket.DISPLAY_STATUSES,
        display_status=SupportTicket.display_status(ticket.get("status")),
        history=history,
        active_admins=[a for a in active_admins if a.get("status") == "active"],
    )


@admin_bp.route("/support/<int:ticket_id>/update", methods=["POST"])
@admin_required
def support_ticket_update(ticket_id):
    from models import SupportTicket

    admin_id = session.get("admin_id")
    admin_role = session.get("admin_role", "admin")

    is_ajax = (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or request.is_json
        or "application/json" in request.headers.get("Accept", "")
    )

    ticket = SupportTicket.get_by_id(ticket_id)
    if not ticket:
        if is_ajax:
            return jsonify({"success": False, "message": "Support ticket not found."}), 404
        flash("Support ticket not found.", "danger")
        return redirect(url_for("admin.support_tickets"))

    if not SupportTicket.can_admin_access(admin_id, admin_role, ticket):
        msg = "Access denied. You are not assigned to manage this support ticket."
        if is_ajax:
            return jsonify({"success": False, "message": msg}), 403
        flash(msg, "danger")
        return redirect(url_for("admin.support_tickets"))

    payload = request.get_json(silent=True) if request.is_json else request.form
    new_status = (payload.get("status") or "").strip()
    admin_reply = payload.get("admin_reply")

    norm_status = SupportTicket.normalize_status(new_status)
    if not norm_status:
        msg = "Invalid status selected. Allowed: Pending, Under Review, Resolved, Rejected."
        if is_ajax:
            return jsonify({"success": False, "message": msg}), 400
        flash(msg, "danger")
        return redirect(url_for("admin.support_ticket_detail", ticket_id=ticket_id))

    if admin_reply is not None and not isinstance(admin_reply, str):
        if is_ajax:
            return jsonify({"success": False, "message": "Invalid admin reply."}), 400
        flash("Invalid admin reply.", "danger")
        return redirect(url_for("admin.support_ticket_detail", ticket_id=ticket_id))

    if isinstance(admin_reply, str) and len(admin_reply.strip()) > 4000:
        msg = "Admin reply cannot exceed 4000 characters."
        if is_ajax:
            return jsonify({"success": False, "message": msg}), 400
        flash(msg, "danger")
        return redirect(url_for("admin.support_ticket_detail", ticket_id=ticket_id))

    updated = SupportTicket.update_by_admin(ticket_id, status=norm_status, admin_reply=admin_reply, admin_id=admin_id)
    from routes.support import notify_ticket_update
    notify_ticket_update(ticket, updated)
    display_st = SupportTicket.display_status(updated.get("status"))
    log_admin_activity(
        "Update Support Ticket",
        "Support",
        f"Updated ticket {updated['ticket_code']} -> status='{display_st}'",
    )

    if is_ajax:
        return jsonify({
            "success": True,
            "message": f"Ticket {updated['ticket_code']} updated ({display_st}).",
            "display_status": display_st,
            "admin_reply": updated.get("admin_reply") or "",
            "updated_at": updated["updated_at"].strftime("%d %b %Y, %I:%M %p") if updated.get("updated_at") else "—",
            "resolved_at": updated["resolved_at"].strftime("%d %b %Y, %I:%M %p") if updated.get("resolved_at") else None,
        })

    flash(f"Ticket {updated['ticket_code']} updated successfully ({display_st}).", "success")
    return redirect(url_for("admin.support_ticket_detail", ticket_id=ticket_id))


@admin_bp.route("/support/<int:ticket_id>/reassign", methods=["POST"])
@admin_required
def support_ticket_reassign(ticket_id):
    if session.get("admin_role") != "superadmin":
        flash("Access denied. Only Super Admin can reassign support tickets.", "danger")
        return redirect(url_for("admin.support_tickets"))

    from models import SupportTicket
    new_admin_id = request.form.get("assigned_admin_id", type=int)
    note = request.form.get("note", "").strip() or None
    try:
        updated = SupportTicket.reassign_ticket(
            ticket_id=ticket_id,
            new_admin_id=new_admin_id,
            changed_by_admin_id=session.get("admin_id"),
            note=note,
        )
        if not updated:
            flash("Support ticket not found.", "danger")
            return redirect(url_for("admin.support_tickets"))
        log_admin_activity("Reassign Support Ticket", "Support", f"Reassigned {updated['ticket_code']} to admin_id={new_admin_id}")
        flash(f"Ticket {updated['ticket_code']} assignment updated.", "success")
    except ValueError as err:
        flash(str(err), "danger")
    return redirect(url_for("admin.support_ticket_detail", ticket_id=ticket_id))
