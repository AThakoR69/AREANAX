import os
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from models import Tournament, Team, Match, User
from utils.db import query_db, execute_db
from utils.helper import login_required, create_user_notification
from utils.validation import validate_email, validate_phone, validate_in_game_uid, allowed_file, sanitize_filename_secure
from config import Config
from utils.logger import app_logger

tournament_bp = Blueprint("tournament", __name__)


@tournament_bp.route("/tournaments")
def tournament_list():
    game_filter = request.args.get("game", "All")
    status_filter = request.args.get("status", "All")
    search_query = request.args.get("q", "").strip()

    tournaments = Tournament.get_all(game=game_filter, status=status_filter, search=search_query)

    # Attach team registration counts
    for tourney in tournaments:
        reg = query_db(
            "SELECT COUNT(id) as count FROM teams WHERE tournament_id = %s",
            (tourney["id"],),
            one=True
        )
        tourney["registered_count"] = reg["count"] if reg else 0

    return render_template(
        "tournament.html",
        tournaments=tournaments,
        current_game=game_filter,
        current_status=status_filter,
        search_query=search_query
    )


@tournament_bp.route("/tournaments/<int:tourney_id>")
def tournament_details(tourney_id):
    tourney = Tournament.get_by_id(tourney_id)
    if not tourney:
        flash("Tournament not found.", "danger")
        return redirect(url_for("tournament.tournament_list"))

    # Registered squads
    teams = Team.get_by_tournament(tourney_id)
    matches = Match.get_by_tournament(tourney_id)
    
    # Check if logged-in user is already registered in this tournament
    user_team = None
    if "user_id" in session:
        user_team = query_db(
            "SELECT * FROM teams WHERE tournament_id = %s AND user_id = %s",
            (tourney_id, session["user_id"]),
            one=True
        )

    return render_template(
        "tournament_details.html",
        tournament=tourney,
        teams=teams,
        matches=matches,
        user_team=user_team,
        slots_remaining=max(0, tourney["slots"] - len(teams))
    )


@tournament_bp.route("/tournaments/<int:tourney_id>/register", methods=["GET", "POST"])
@login_required
def register_team(tourney_id):
    tourney = Tournament.get_by_id(tourney_id)
    if not tourney:
        flash("Tournament not found.", "danger")
        return redirect(url_for("tournament.tournament_list"))

    # Check slot availability
    teams_count = query_db("SELECT COUNT(id) as count FROM teams WHERE tournament_id = %s", (tourney_id,), one=True)
    if teams_count and teams_count["count"] >= tourney["slots"]:
        flash("Sorry, this tournament has reached its maximum team slot capacity.", "warning")
        return redirect(url_for("tournament.tournament_details", tourney_id=tourney_id))

    user_id = session.get("user_id")
    user = User.get_by_id(user_id)

    # Check if user already registered a team for this tournament
    existing = query_db("SELECT id FROM teams WHERE tournament_id = %s AND user_id = %s", (tourney_id, user_id), one=True)
    if existing:
        flash("You have already registered a team for this tournament.", "info")
        return redirect(url_for("tournament.tournament_details", tourney_id=tourney_id))

    if request.method == "POST":
        team_name = request.form.get("team_name", "").strip()
        leader_name = request.form.get("leader_name", "").strip()
        leader_email = request.form.get("leader_email", "").strip().lower()
        leader_uid = request.form.get("leader_uid", "").strip()
        leader_phone = request.form.get("leader_phone", "").strip()

        # 4 Players
        player_names = request.form.getlist("player_name[]")
        player_uids = request.form.getlist("player_uid[]")
        player_roles = request.form.getlist("player_role[]")

        # Validation
        if not team_name or not leader_name or not leader_email or not leader_uid or not leader_phone:
            flash("All captain and squad header fields are required.", "danger")
            return render_template("register_team.html", tournament=tourney, user=user)

        if not validate_email(leader_email):
            flash("Please provide a valid leader email address.", "danger")
            return render_template("register_team.html", tournament=tourney, user=user)

        # Ensure 4 players provided
        if len(player_names) < 4 or any(not p.strip() for p in player_names[:4]):
            flash("Please specify all 4 squad player names.", "danger")
            return render_template("register_team.html", tournament=tourney, user=user)

        # Check duplicate UIDs in submission
        clean_uids = [u.strip() for u in player_uids[:4] if u.strip()]
        if len(set(clean_uids)) != len(clean_uids):
            flash("Each squad player must have a unique in-game UID.", "danger")
            return render_template("register_team.html", tournament=tourney, user=user)

        # Handle Logo Upload
        logo_filename = "default_team.png"
        if "team_logo" in request.files:
            file = request.files["team_logo"]
            if file and allowed_file(file.filename):
                os.makedirs(Config.TEAM_UPLOAD_DIR, exist_ok=True)
                logo_filename = sanitize_filename_secure(file.filename, prefix="team")
                file.save(os.path.join(Config.TEAM_UPLOAD_DIR, logo_filename))

        # Save Team
        team_id = Team.create(
            tournament_id=tourney_id,
            user_id=user_id,
            team_name=team_name,
            leader_name=leader_name,
            leader_email=leader_email,
            leader_uid=leader_uid,
            leader_phone=leader_phone,
            logo_image=logo_filename
        )

        # Save Squad Players
        players_data = []
        for i in range(len(player_names)):
            if player_names[i].strip():
                players_data.append({
                    "name": player_names[i].strip(),
                    "uid": player_uids[i].strip() if i < len(player_uids) else leader_uid,
                    "role": player_roles[i].strip() if i < len(player_roles) else "Assaulter"
                })

        Team.add_players(team_id, players_data)

        # Create user notification
        create_user_notification(
            user_id,
            f"Squad Registered: {team_name}",
            f"Successfully registered for {tourney['title']}. Room ID will be broadcasted 15 mins before match.",
            "success"
        )

        flash(f"Team '{team_name}' registered successfully for {tourney['title']}!", "success")
        return redirect(url_for("tournament.tournament_details", tourney_id=tourney_id))

    return render_template("register_team.html", tournament=tourney, user=user)
