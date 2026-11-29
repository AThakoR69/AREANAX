import os
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from models import Tournament, Team, Match, User
from utils.db import query_db
from utils.helper import login_required, create_user_notification, strip_room_credentials
from utils.validation import (
    validate_email,
    validate_phone,
    validate_in_game_uid,
    validate_image_upload,
    validate_player_role,
    sanitize_filename_secure,
)
from config import Config
from utils.logger import app_logger
from utils.games import (
    get_player_roles,
    get_roster_size,
    get_slot_limit,
    game_format_note,
    team_logo_url,
    RegistrationCapacityError,
    DuplicateRegistrationError,
)

tournament_bp = Blueprint("tournament", __name__)


def _registration_context(tourney, user=None, form=None):
    from models import UserGameUID
    from utils.games import canonicalize_game
    game = tourney.get("game")
    user_game_uid = None
    if user and user.get("id"):
        matched_uid = UserGameUID.get_by_user_and_game(user["id"], game)
        if matched_uid:
            user_game_uid = matched_uid.get("in_game_uid")
        elif user.get("in_game_uid"):
            user_game_uid = user.get("in_game_uid")

    is_bgmi = (canonicalize_game(game) == "BGMI")

    return {
        "tournament": tourney,
        "user": user,
        "user_game_uid": user_game_uid,
        "is_bgmi": is_bgmi,
        "player_roles": get_player_roles(game),
        "roster_size": get_roster_size(game, tourney),
        "slot_limit": get_slot_limit(game),
        "format_note": game_format_note(game),
        "form": form or {},
    }


@tournament_bp.route("/tournaments")
def tournament_list():
    game_filter = request.args.get("game", "All")
    status_filter = request.args.get("status", "All")
    search_query = request.args.get("q", "").strip()

    tournaments = Tournament.get_all(game=game_filter, status=status_filter, search=search_query)
    tournaments = strip_room_credentials(tournaments)

    for tourney in tournaments:
        reg = query_db(
            "SELECT COUNT(id) as count FROM teams WHERE tournament_id = %s",
            (tourney["id"],),
            one=True
        )
        tourney["registered_count"] = reg["count"] if reg else 0
        tourney["logo_note"] = game_format_note(tourney.get("game"))

    return render_template(
        "tournament.html",
        tournaments=tournaments,
        current_game=game_filter,
        current_status=status_filter,
        search_query=search_query,
        active_games=Config.ACTIVE_GAMES,
    )


@tournament_bp.route("/tournaments/<int:tourney_id>")
def tournament_details(tourney_id):
    tourney = Tournament.get_by_id(tourney_id)
    if not tourney:
        flash("Tournament not found.", "danger")
        return redirect(url_for("tournament.tournament_list"))

    teams = Team.get_by_tournament(tourney_id)
    matches = Match.get_by_tournament(tourney_id)
    tourney = strip_room_credentials(tourney)
    matches = strip_room_credentials(matches)

    for team in teams:
        team["logo_url"] = team_logo_url(team.get("logo_image"))

    user_team = None
    if "user_id" in session:
        user_team = query_db(
            "SELECT * FROM teams WHERE tournament_id = %s AND user_id = %s",
            (tourney_id, session["user_id"]),
            one=True
        )

    is_editing_locked = Team.is_editing_locked(tourney_id)

    return render_template(
        "tournament_details.html",
        tournament=tourney,
        teams=teams,
        matches=matches,
        user_team=user_team,
        is_editing_locked=is_editing_locked,
        slots_remaining=max(0, tourney["slots"] - len(teams)),
        roster_size=get_roster_size(tourney.get("game"), tourney),
        format_note=game_format_note(tourney.get("game")),
        slot_limit=get_slot_limit(tourney.get("game")),
    )


@tournament_bp.route("/tournaments/<int:tourney_id>/register", methods=["GET", "POST"])
@login_required
def register_team(tourney_id):
    tourney = Tournament.get_by_id(tourney_id)
    if not tourney:
        flash("Tournament not found.", "danger")
        return redirect(url_for("tournament.tournament_list"))

    user_id = session.get("user_id")
    user = User.get_by_id(user_id)
    roster_size = get_roster_size(tourney.get("game"), tourney)
    allowed_roles = get_player_roles(tourney.get("game"))

    existing = query_db(
        "SELECT id FROM teams WHERE tournament_id = %s AND user_id = %s",
        (tourney_id, user_id),
        one=True
    )
    if existing:
        flash("You have already registered a team for this tournament.", "info")
        return redirect(url_for("tournament.tournament_details", tourney_id=tourney_id))

    teams_count = query_db(
        "SELECT COUNT(id) as count FROM teams WHERE tournament_id = %s",
        (tourney_id,),
        one=True
    )
    if teams_count and teams_count["count"] >= tourney["slots"]:
        flash("Sorry, this tournament has reached its maximum team slot capacity.", "warning")
        return redirect(url_for("tournament.tournament_details", tourney_id=tourney_id))

    from models import Ban
    from models import UserGameUID
    matched_uid = UserGameUID.get_by_user_and_game(user_id, tourney.get("game")) if user_id else None
    user_saved_uid = matched_uid.get("in_game_uid") if matched_uid else (user.get("in_game_uid") if user else None)
    if user_saved_uid and Ban.is_uid_banned(user_saved_uid, tourney["game"]):
        flash(f"Your registered UID '{user_saved_uid}' is banned for {tourney['game']} tournaments. You cannot join this tournament.", "danger")
        return redirect(url_for("tournament.tournament_details", tourney_id=tourney_id))

    if request.method == "POST":
        team_name = request.form.get("team_name", "").strip()
        leader_name = request.form.get("leader_name", "").strip()
        leader_email = request.form.get("leader_email", "").strip().lower()
        leader_uid = request.form.get("leader_uid", "").strip()
        leader_phone = request.form.get("leader_phone", "").strip()

        player_names = request.form.getlist("player_name[]")
        player_uids = request.form.getlist("player_uid[]")
        player_roles = request.form.getlist("player_role[]")

        form_state = request.form

        if not team_name or not leader_name or not leader_email or not leader_uid or not leader_phone:
            flash("All captain and squad header fields are required.", "danger")
            return render_template("register_team.html", **_registration_context(tourney, user, form_state))

        if not validate_email(leader_email):
            flash("Please provide a valid leader email address.", "danger")
            return render_template("register_team.html", **_registration_context(tourney, user, form_state))

        if not validate_phone(leader_phone):
            flash("Please provide a valid contact number for the IGL.", "danger")
            return render_template("register_team.html", **_registration_context(tourney, user, form_state))

        # Advanced Ban Checks (Update 7.0)
        if Ban.is_email_banned(leader_email):
            flash(f"Captain email '{leader_email}' is suspended/banned from tournament registrations.", "danger")
            return render_template("register_team.html", **_registration_context(tourney, user, form_state))

        if Ban.is_uid_banned(leader_uid, tourney["game"]):
            flash(f"Captain in-game UID '{leader_uid}' is banned for {tourney['game']} tournaments.", "danger")
            return render_template("register_team.html", **_registration_context(tourney, user, form_state))

        named = [p.strip() for p in player_names[:roster_size]]
        if len(named) < roster_size or any(not p for p in named):
            flash(f"Please specify all {roster_size} squad player names.", "danger")
            return render_template("register_team.html", **_registration_context(tourney, user, form_state))

        clean_uids = [u.strip() for u in player_uids[:roster_size]]
        if any(not uid or not validate_in_game_uid(uid) for uid in clean_uids):
            flash("Each squad player must have a valid unique in-game UID.", "danger")
            return render_template("register_team.html", **_registration_context(tourney, user, form_state))
        if len(set(u.lower() for u in clean_uids)) != len(clean_uids):
            flash("Each squad player must have a unique in-game UID.", "danger")
            return render_template("register_team.html", **_registration_context(tourney, user, form_state))

        for p_idx, uid in enumerate(clean_uids, start=1):
            if Ban.is_uid_banned(uid, tourney["game"]):
                p_name = named[p_idx - 1]
                flash(f"Player {p_idx} ({p_name}) with in-game UID '{uid}' is banned for {tourney['game']} tournaments.", "danger")
                return render_template("register_team.html", **_registration_context(tourney, user, form_state))

        # Duplicate UID already registered in this tournament
        existing_uids = query_db(
            """
            SELECT tp.in_game_uid
            FROM team_players tp
            JOIN teams tm ON tm.id = tp.team_id
            WHERE tm.tournament_id = %s
            """,
            (tourney_id,),
        ) or []
        taken = {str(row["in_game_uid"]).strip().lower() for row in existing_uids if row.get("in_game_uid")}
        if any(uid.lower() in taken for uid in clean_uids):
            flash("One or more in-game UIDs are already registered in this tournament.", "danger")
            return render_template("register_team.html", **_registration_context(tourney, user, form_state))

        from utils.games import canonicalize_game
        is_bgmi = (canonicalize_game(tourney.get("game")) == "BGMI")
        players_data = []
        for i in range(roster_size):
            if is_bgmi and i == 0:
                role = "IGL"
            else:
                role = player_roles[i].strip() if i < len(player_roles) and player_roles[i].strip() else allowed_roles[0]
                if is_bgmi and role.upper() == "IGL" and i > 0:
                    flash("IGL role is exclusively reserved for the squad captain (Player 1). Squad members must select a valid non-IGL role.", "danger")
                    return render_template("register_team.html", **_registration_context(tourney, user, form_state))

            if not validate_player_role(tourney["game"], role):
                flash(f"Invalid role '{role}' for {tourney['game']}.", "danger")
                return render_template("register_team.html", **_registration_context(tourney, user, form_state))
            players_data.append({
                "name": named[i],
                "uid": clean_uids[i],
                "role": role,
            })

        logo_filename = Config.DEFAULT_TEAM_LOGO
        if "team_logo" in request.files:
            file = request.files["team_logo"]
            if file and file.filename:
                ok, err = validate_image_upload(
                    file,
                    allowed_extensions=Config.TEAM_LOGO_EXTENSIONS,
                    max_size_bytes=Config.TEAM_LOGO_MAX_BYTES,
                )
                if not ok:
                    flash(err, "danger")
                    return render_template("register_team.html", **_registration_context(tourney, user, form_state))
                os.makedirs(Config.TEAM_UPLOAD_DIR, exist_ok=True)
                logo_filename = sanitize_filename_secure(file.filename, prefix="team")
                dest = os.path.join(Config.TEAM_UPLOAD_DIR, logo_filename)
                file.save(dest)

        try:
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
        except RegistrationCapacityError as e:
            flash(str(e), "warning")
            return redirect(url_for("tournament.tournament_details", tourney_id=tourney_id))
        except DuplicateRegistrationError as e:
            flash(str(e), "info")
            return redirect(url_for("tournament.tournament_details", tourney_id=tourney_id))
        except Exception as e:
            app_logger.error(f"Team registration failed: {e}")
            flash("Could not complete registration. Please try again.", "danger")
            return render_template("register_team.html", **_registration_context(tourney, user, form_state))

        Team.add_players(team_id, players_data)

        create_user_notification(
            user_id,
            f"Squad Registered: {team_name}",
            f"Successfully registered for {tourney['title']}. Room ID will be broadcasted 15 mins before match.",
            "success"
        )

        flash(f"Team '{team_name}' registered successfully for {tourney['title']}!", "success")
        return redirect(url_for("tournament.tournament_details", tourney_id=tourney_id))

    return render_template("register_team.html", **_registration_context(tourney, user))


@tournament_bp.route("/teams/<int:team_id>/edit-registration", methods=["GET", "POST"])
@login_required
def edit_registration(team_id):
    team = Team.get_by_id(team_id)
    if not team:
        flash("Team registration record not found.", "danger")
        return redirect(url_for("user.dashboard"))

    user_id = session.get("user_id")
    admin_role = session.get("admin_role")

    # Access control: user must own the team OR be an admin
    if team.get("user_id") != user_id and not admin_role:
        flash("Access denied. You can only edit your own squad registration.", "danger")
        return redirect(url_for("user.dashboard"))

    tourney = Tournament.get_by_id(team["tournament_id"])
    if not tourney:
        flash("Associated tournament not found.", "danger")
        return redirect(url_for("user.dashboard"))

    # Check if registration editing is locked (room credentials successfully sent)
    if Team.is_editing_locked(tourney["id"], team_id):
        flash("Registration editing is permanently locked because match room credentials have already been dispatched.", "warning")
        return redirect(url_for("tournament.tournament_details", tourney_id=tourney["id"]))

    roster_size = get_roster_size(tourney.get("game"), tourney)
    allowed_roles = get_player_roles(tourney.get("game"))
    current_players = Team.get_players(team_id) or []
    from utils.games import canonicalize_game
    is_bgmi = (canonicalize_game(tourney.get("game")) == "BGMI")

    if request.method == "POST":
        team_name = request.form.get("team_name", "").strip()
        leader_name = request.form.get("leader_name", "").strip()
        leader_phone = request.form.get("leader_phone", "").strip()
        leader_uid = request.form.get("leader_uid", "").strip()

        player_names = request.form.getlist("player_name[]")
        player_uids = request.form.getlist("player_uid[]")
        player_roles = request.form.getlist("player_role[]")
        form_state = request.form

        # Validation
        if not team_name or not leader_name or not leader_uid or not leader_phone:
            flash("All captain and squad header fields are required.", "danger")
            return render_template("edit_registration.html", team=team, tournament=tourney, roster=current_players,
                                   roster_size=roster_size, player_roles=allowed_roles, is_bgmi=is_bgmi, form=form_state)

        if not validate_phone(leader_phone):
            flash("Please provide a valid contact number for the IGL.", "danger")
            return render_template("edit_registration.html", team=team, tournament=tourney, roster=current_players,
                                   roster_size=roster_size, player_roles=allowed_roles, is_bgmi=is_bgmi, form=form_state)

        from models import Ban
        if Ban.is_uid_banned(leader_uid, tourney["game"]):
            flash(f"Captain in-game UID '{leader_uid}' is banned for {tourney['game']} tournaments.", "danger")
            return render_template("edit_registration.html", team=team, tournament=tourney, roster=current_players,
                                   roster_size=roster_size, player_roles=allowed_roles, is_bgmi=is_bgmi, form=form_state)

        named = [p.strip() for p in player_names[:roster_size]]
        if len(named) < roster_size or any(not p for p in named):
            flash(f"Please specify all {roster_size} squad player names.", "danger")
            return render_template("edit_registration.html", team=team, tournament=tourney, roster=current_players,
                                   roster_size=roster_size, player_roles=allowed_roles, is_bgmi=is_bgmi, form=form_state)

        clean_uids = [u.strip() for u in player_uids[:roster_size]]
        if any(not uid or not validate_in_game_uid(uid) for uid in clean_uids):
            flash("Each squad player must have a valid unique in-game UID (4-25 alphanumeric).", "danger")
            return render_template("edit_registration.html", team=team, tournament=tourney, roster=current_players,
                                   roster_size=roster_size, player_roles=allowed_roles, is_bgmi=is_bgmi, form=form_state)

        if len(set(u.lower() for u in clean_uids)) != len(clean_uids):
            flash("Each squad player must have a unique in-game UID within the team.", "danger")
            return render_template("edit_registration.html", team=team, tournament=tourney, roster=current_players,
                                   roster_size=roster_size, player_roles=allowed_roles, is_bgmi=is_bgmi, form=form_state)

        # Check banned UIDs for squad players
        for p_idx, uid in enumerate(clean_uids, start=1):
            if Ban.is_uid_banned(uid, tourney["game"]):
                p_name = named[p_idx - 1]
                flash(f"Player {p_idx} ({p_name}) with UID '{uid}' is banned for {tourney['game']} tournaments.", "danger")
                return render_template("edit_registration.html", team=team, tournament=tourney, roster=current_players,
                                       roster_size=roster_size, player_roles=allowed_roles, is_bgmi=is_bgmi, form=form_state)

        # Check duplicate UID already registered in this tournament by OTHER teams
        other_team_uids = query_db(
            """
            SELECT tp.in_game_uid
            FROM team_players tp
            JOIN teams tm ON tm.id = tp.team_id
            WHERE tm.tournament_id = %s AND tm.id != %s
            """,
            (tourney["id"], team_id),
        ) or []
        taken = {str(row["in_game_uid"]).strip().lower() for row in other_team_uids if row.get("in_game_uid")}
        if any(uid.lower() in taken for uid in clean_uids):
            flash("One or more in-game UIDs are already registered by another team in this tournament.", "danger")
            return render_template("edit_registration.html", team=team, tournament=tourney, roster=current_players,
                                   roster_size=roster_size, player_roles=allowed_roles, is_bgmi=is_bgmi, form=form_state)

        # Build player data
        players_data = []
        for i in range(roster_size):
            if is_bgmi and i == 0:
                role = "IGL"
            else:
                role = player_roles[i].strip() if i < len(player_roles) and player_roles[i].strip() else allowed_roles[0]
                if is_bgmi and role.upper() == "IGL" and i > 0:
                    flash("IGL role is exclusively reserved for the squad captain (Player 1).", "danger")
                    return render_template("edit_registration.html", team=team, tournament=tourney, roster=current_players,
                                           roster_size=roster_size, player_roles=allowed_roles, is_bgmi=is_bgmi, form=form_state)

            if not validate_player_role(tourney["game"], role):
                flash(f"Invalid role '{role}' for {tourney['game']}.", "danger")
                return render_template("edit_registration.html", team=team, tournament=tourney, roster=current_players,
                                       roster_size=roster_size, player_roles=allowed_roles, is_bgmi=is_bgmi, form=form_state)
            players_data.append({
                "name": named[i],
                "uid": clean_uids[i],
                "role": role,
            })

        # Logo replacement (optional)
        logo_filename = None
        if "team_logo" in request.files:
            file = request.files["team_logo"]
            if file and file.filename:
                ok, err = validate_image_upload(
                    file,
                    allowed_extensions=Config.TEAM_LOGO_EXTENSIONS,
                    max_size_bytes=Config.TEAM_LOGO_MAX_BYTES,
                )
                if not ok:
                    flash(err, "danger")
                    return render_template("edit_registration.html", team=team, tournament=tourney, roster=current_players,
                                           roster_size=roster_size, player_roles=allowed_roles, is_bgmi=is_bgmi, form=form_state)
                os.makedirs(Config.TEAM_UPLOAD_DIR, exist_ok=True)
                logo_filename = sanitize_filename_secure(file.filename, prefix="team")
                dest = os.path.join(Config.TEAM_UPLOAD_DIR, logo_filename)
                file.save(dest)

        success, msg = Team.update_registration(
            team_id=team_id,
            team_name=team_name,
            leader_name=leader_name,
            leader_phone=leader_phone,
            leader_uid=leader_uid,
            players_data=players_data,
            logo_image=logo_filename,
            edited_by_user_id=user_id
        )

        if not success:
            flash(msg, "danger")
            return render_template("edit_registration.html", team=team, tournament=tourney, roster=current_players,
                                   roster_size=roster_size, player_roles=allowed_roles, is_bgmi=is_bgmi, form=form_state)

        flash(f"Squad registration for '{team_name}' updated successfully!", "success")
        return redirect(url_for("tournament.tournament_details", tourney_id=tourney["id"]))

    return render_template(
        "edit_registration.html",
        team=team,
        tournament=tourney,
        roster=current_players,
        roster_size=roster_size,
        player_roles=allowed_roles,
        is_bgmi=is_bgmi,
        form={}
    )

