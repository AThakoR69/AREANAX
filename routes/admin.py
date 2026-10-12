import os
from flask import Blueprint, render_template, request, redirect, url_for, session, flash, jsonify
from models import Admin, Tournament, Team, Match, User, Leaderboard
from utils.helper import admin_required, log_admin_activity, create_user_notification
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

        admin = Admin.get_by_email_or_username(identifier)
        if not admin or not Admin.verify_password(admin["password_hash"], password):
            flash("Invalid administrator credentials.", "danger")
            return render_template("admin/admin_login.html")

        session["admin_id"] = admin["id"]
        session["admin_username"] = admin["username"]
        session["admin_email"] = admin["email"]
        session["admin_role"] = admin["role"]

        Admin.update_last_login(admin["id"])
        log_admin_activity("Admin Login", "Authentication", f"Logged in from {request.remote_addr}")

        flash(f"Welcome back, Administrator {admin['username']}!", "success")
        return redirect(url_for("admin.dashboard"))

    return render_template("admin/admin_login.html")


@admin_bp.route("/logout")
def logout():
    log_admin_activity("Admin Logout", "Authentication")
    session.pop("admin_id", None)
    session.pop("admin_username", None)
    session.pop("admin_email", None)
    session.pop("admin_role", None)
    flash("Administrator session logged out.", "info")
    return redirect(url_for("admin.admin_login"))


@admin_bp.route("/dashboard")
@admin_required
def dashboard():
    total_users = User.count()
    total_tournaments = Tournament.count()
    total_teams = Team.count()
    total_matches = Match.count()

    recent_tournaments = query_db("SELECT * FROM tournaments ORDER BY id DESC LIMIT 5")
    recent_teams = query_db(
        """
        SELECT t.*, tour.title as tournament_title
        FROM teams t
        JOIN tournaments tour ON t.tournament_id = tour.id
        ORDER BY t.id DESC LIMIT 5
        """
    )
    recent_logs = query_db("SELECT * FROM activity_logs ORDER BY id DESC LIMIT 8")

    return render_template(
        "admin/dashboard.html",
        total_users=total_users,
        total_tournaments=total_tournaments,
        total_teams=total_teams,
        total_matches=total_matches,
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
    user = User.get_by_id(user_id)
    if user:
        new_status = "banned" if user["status"] == "active" else "active"
        execute_db("UPDATE users SET status = %s WHERE id = %s", (new_status, user_id))
        log_admin_activity("Toggle User Status", "Users", f"User {user_id} set to {new_status}")
        flash(f"User {user['name']} status updated to {new_status}.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/tournaments")
@admin_required
def tournaments():
    tourneys = query_db(
        """
        SELECT t.*, COUNT(tm.id) as registered_count
        FROM tournaments t
        LEFT JOIN teams tm ON t.id = tm.tournament_id
        GROUP BY t.id
        ORDER BY t.match_date DESC, t.id DESC
        """
    )
    return render_template("admin/tournaments.html", tournaments=tourneys)


@admin_bp.route("/tournaments/add", methods=["GET", "POST"])
@admin_required
def add_tournament():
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

        banner_filename = "default_banner.jpg"
        if "banner" in request.files:
            file = request.files["banner"]
            if file and allowed_file(file.filename):
                os.makedirs(Config.TOURNAMENT_UPLOAD_DIR, exist_ok=True)
                banner_filename = sanitize_filename_secure(file.filename, prefix="tourney")
                file.save(os.path.join(Config.TOURNAMENT_UPLOAD_DIR, banner_filename))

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
        map_pool = ["Erangel", "Miramar", "Sanhok", "Vikendi", "Erangel"]
        for m_num in range(1, match_format + 1):
            map_name = map_pool[(m_num - 1) % len(map_pool)]
            Match.create(tourney_id, m_num, map_name)

        log_admin_activity("Create Tournament", "Tournaments", f"Created '{title}' ID {tourney_id}")
        flash(f"Tournament '{title}' created successfully with {match_format} match slots.", "success")
        return redirect(url_for("admin.tournaments"))

    return render_template("admin/add_tournament.html")


@admin_bp.route("/tournaments/<int:tourney_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_tournament(tourney_id):
    tourney = Tournament.get_by_id(tourney_id)
    if not tourney:
        flash("Tournament not found.", "danger")
        return redirect(url_for("admin.tournaments"))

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

        banner_filename = None
        if "banner" in request.files:
            file = request.files["banner"]
            if file and allowed_file(file.filename):
                os.makedirs(Config.TOURNAMENT_UPLOAD_DIR, exist_ok=True)
                banner_filename = sanitize_filename_secure(file.filename, prefix="tourney")
                file.save(os.path.join(Config.TOURNAMENT_UPLOAD_DIR, banner_filename))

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

    return render_template("admin/edit_tournament.html", tournament=tourney)


@admin_bp.route("/tournaments/<int:tourney_id>/delete", methods=["POST"])
@admin_required
def delete_tournament(tourney_id):
    Tournament.delete(tourney_id)
    log_admin_activity("Delete Tournament", "Tournaments", f"Deleted Tournament #{tourney_id}")
    flash(f"Tournament #{tourney_id} has been deleted.", "info")
    return redirect(url_for("admin.tournaments"))


@admin_bp.route("/tournaments/<int:tourney_id>/send-credentials", methods=["POST"])
@admin_required
def send_credentials(tourney_id):
    room_id = request.form.get("room_id", "").strip()
    room_password = request.form.get("room_password", "").strip()

    if not room_id or not room_password:
        flash("Both Room ID and Room Password are required.", "danger")
        return redirect(url_for("admin.tournaments"))

    Tournament.update_room_credentials(tourney_id, room_id, room_password)
    tourney = Tournament.get_by_id(tourney_id)
    teams = Team.get_by_tournament(tourney_id)

    dispatched_count = 0
    for team in teams:
        # 1. Send Email to Captain
        send_room_credentials_email(
            team_name=team["team_name"],
            leader_name=team["leader_name"],
            leader_email=team["leader_email"],
            tournament_title=tourney["title"],
            room_id=room_id,
            room_password=room_password,
            match_date=str(tourney["match_date"]),
            match_time=str(tourney["match_time"])
        )
        dispatched_count += 1

        # 2. Add In-App User Notification if registered through account
        if team.get("user_id"):
            create_user_notification(
                user_id=team["user_id"],
                title=f"Room Access Live: {tourney['title']}",
                message=f"Room ID: {room_id} | Password: {room_password}. Please join match slot on schedule.",
                notif_type="match"
            )

    log_admin_activity("Send Room Credentials", "Tournaments", f"Sent credentials for Tourney #{tourney_id} to {dispatched_count} teams.")
    flash(f"Room ID & Password saved and dispatched to {dispatched_count} team captains via email/dashboard.", "success")
    return redirect(url_for("admin.tournaments"))


@admin_bp.route("/teams")
@admin_required
def teams():
    all_teams = query_db(
        """
        SELECT t.*, tour.title as tournament_title, tour.game as tournament_game
        FROM teams t
        JOIN tournaments tour ON t.tournament_id = tour.id
        ORDER BY t.id DESC
        """
    )
    return render_template("admin/teams.html", teams=all_teams)


@admin_bp.route("/matches")
@admin_required
def matches():
    tournaments_list = Tournament.get_all()
    selected_tourney_id = request.args.get("tournament_id", type=int)
    if not selected_tourney_id and tournaments_list:
        selected_tourney_id = tournaments_list[0]["id"]

    matches_list = Match.get_by_tournament(selected_tourney_id) if selected_tourney_id else []
    registered_teams = Team.get_by_tournament(selected_tourney_id) if selected_tourney_id else []

    return render_template(
        "admin/matches.html",
        tournaments=tournaments_list,
        selected_tourney_id=selected_tourney_id,
        matches=matches_list,
        teams=registered_teams
    )


@admin_bp.route("/leaderboard")
@admin_required
def leaderboard():
    tournaments_list = Tournament.get_all()
    selected_tourney_id = request.args.get("tournament_id", type=int)
    if not selected_tourney_id and tournaments_list:
        selected_tourney_id = tournaments_list[0]["id"]

    standings = Leaderboard.get_for_tournament(selected_tourney_id) if selected_tourney_id else []

    return render_template(
        "admin/leaderboard.html",
        tournaments=tournaments_list,
        selected_tourney_id=selected_tourney_id,
        standings=standings
    )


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
