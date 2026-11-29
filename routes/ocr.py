import os
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from utils.helper import admin_required, log_admin_activity
from utils.ocr_engine import extract_scoreboard_data, export_ocr_preview_to_excel
from utils.excel_import import import_match_scores_from_excel
from utils.validation import allowed_file, sanitize_filename_secure
from models import Tournament, Match
from config import Config

ocr_bp = Blueprint("ocr", __name__, url_prefix="/admin/ocr")


@ocr_bp.route("/upload", methods=["GET", "POST"])
@admin_required
def upload_ocr():
    from utils.helper import tournament_admin_required
    from models import Team, AdminAssignment
    from utils.excel_import import find_best_team_match

    admin_role = session.get("admin_role", "admin")
    admin_id = session.get("admin_id")

    if admin_role == "superadmin":
        tournaments = Tournament.get_all()
    else:
        tournaments = AdminAssignment.get_assigned_tournaments(admin_id)

    selected_tourney_id = request.args.get("tournament_id", type=int)
    if not selected_tourney_id and tournaments:
        selected_tourney_id = tournaments[0]["id"]

    # Security check for assigned tournament
    if selected_tourney_id and not AdminAssignment.can_manage_tournament(admin_id, admin_role, selected_tourney_id):
        flash("Access denied. You are not assigned to manage this tournament.", "danger")
        return redirect(url_for("admin.dashboard"))

    matches = Match.get_by_tournament(selected_tourney_id) if selected_tourney_id else []
    registered_teams = Team.get_by_tournament(selected_tourney_id) if selected_tourney_id else []

    if request.method == "POST":
        try:
            tournament_id = int(request.form.get("tournament_id"))
            match_id = int(request.form.get("match_id"))
        except (TypeError, ValueError):
            flash("Please select both a valid tournament and match round.", "danger")
            return redirect(request.url)

        if not AdminAssignment.can_manage_tournament(admin_id, admin_role, tournament_id):
            flash("Access denied. You cannot upload scores for this tournament.", "danger")
            return redirect(url_for("admin.dashboard"))

        if "screenshot" not in request.files:
            flash("Please upload a match result screenshot image.", "danger")
            return redirect(request.url)

        file = request.files["screenshot"]
        if file.filename == "" or not allowed_file(file.filename):
            flash("Invalid image format. Allowed: PNG, JPG, JPEG, WEBP.", "danger")
            return redirect(request.url)

        os.makedirs(Config.OCR_UPLOAD_DIR, exist_ok=True)
        filename = sanitize_filename_secure(file.filename, prefix="ocr_screen")
        image_path = os.path.join(Config.OCR_UPLOAD_DIR, filename)
        file.save(image_path)

        # Run OCR extraction
        extracted_data = extract_scoreboard_data(image_path)
        log_admin_activity("OCR Processed", "OCR", f"Extracted {len(extracted_data.get('teams', []))} team lines from {filename}")

        # Match extracted team names against registered teams
        tourney_teams = Team.get_by_tournament(tournament_id)
        if extracted_data.get("teams"):
            for t_item in extracted_data.get("teams", []):
                raw_name = t_item.get("team_name", "")
                matched_id, matched_name, match_type, candidates = find_best_team_match(raw_name, tourney_teams)
                t_item["matched_team_id"] = matched_id
                t_item["matched_team_name"] = matched_name
                t_item["match_type"] = match_type
                t_item["candidates"] = candidates
        elif tourney_teams:
            # Pre-populate preview table with registered squads for rapid manual entry
            extracted_data["teams"] = [
                {
                    "rank": idx + 1,
                    "team_name": t["team_name"],
                    "kills": 0,
                    "matched_team_id": t["id"],
                    "matched_team_name": t["team_name"],
                    "match_type": "exact",
                    "confidence": 1.0,
                    "candidates": []
                }
                for idx, t in enumerate(tourney_teams)
            ]

        match_record = Match.get_by_id(match_id)
        return render_template(
            "admin/upload_ocr.html",
            tournaments=tournaments,
            selected_tourney_id=tournament_id,
            matches=matches,
            selected_match_id=match_id,
            selected_match=match_record,
            extracted_data=extracted_data,
            screenshot_file=filename,
            registered_teams=tourney_teams,
            preview_mode=True
        )

    return render_template(
        "admin/upload_ocr.html",
        tournaments=tournaments,
        selected_tourney_id=selected_tourney_id,
        matches=matches,
        registered_teams=registered_teams,
        preview_mode=False
    )


@ocr_bp.route("/confirm-import", methods=["POST"])
@admin_required
def confirm_ocr_import():
    try:
        tournament_id = int(request.form.get("tournament_id"))
        match_id = int(request.form.get("match_id"))
    except (TypeError, ValueError):
        flash("Invalid tournament or match identifier.", "danger")
        return redirect(url_for("ocr.upload_ocr"))

    admin_role = session.get("admin_role", "admin")
    admin_id = session.get("admin_id")
    if not AdminAssignment.can_manage_tournament(admin_id, admin_role, tournament_id):
        flash("Access denied. You cannot upload scores for this tournament.", "danger")
        return redirect(url_for("admin.dashboard"))

    ranks = request.form.getlist("rank[]")
    teams = request.form.getlist("team_name[]")
    kills = request.form.getlist("kills[]")
    p1_kills = request.form.getlist("player1_kills[]")
    p2_kills = request.form.getlist("player2_kills[]")
    p3_kills = request.form.getlist("player3_kills[]")
    p4_kills = request.form.getlist("player4_kills[]")
    damages = request.form.getlist("damage[]")

    data = {"teams": []}
    for idx, (r, t, k) in enumerate(zip(ranks, teams, kills)):
        if t.strip():
            try:
                row_item = {
                    "rank": int(r),
                    "team_name": t.strip(),
                    "kills": int(k)
                }
                if idx < len(p1_kills) and p1_kills[idx].strip():
                    try: row_item["player1_kills"] = int(p1_kills[idx])
                    except ValueError: pass
                if idx < len(p2_kills) and p2_kills[idx].strip():
                    try: row_item["player2_kills"] = int(p2_kills[idx])
                    except ValueError: pass
                if idx < len(p3_kills) and p3_kills[idx].strip():
                    try: row_item["player3_kills"] = int(p3_kills[idx])
                    except ValueError: pass
                if idx < len(p4_kills) and p4_kills[idx].strip():
                    try: row_item["player4_kills"] = int(p4_kills[idx])
                    except ValueError: pass
                if idx < len(damages) and damages[idx].strip():
                    try: row_item["damage"] = int(damages[idx])
                    except ValueError: pass

                data["teams"].append(row_item)
            except ValueError:
                pass

    if not data["teams"]:
        flash("No valid score rows found to import.", "warning")
        return redirect(url_for("ocr.upload_ocr"))

    # Export to match_result.xlsx
    excel_file = export_ocr_preview_to_excel(data, f"ocr_match_{match_id}_result.xlsx")

    # Run standard Excel import pipeline
    result = import_match_scores_from_excel(excel_file, tournament_id, match_id)

    if not result.get("success"):
        for err in result.get("errors", []):
            flash(err, "danger")
        return redirect(url_for("ocr.upload_ocr", tournament_id=tournament_id))

    log_admin_activity(
        "OCR Confirmed & Imported",
        "OCR",
        f"Saved {result['inserted_count']} scores into Match #{match_id}"
    )
    flash(
        f"OCR results confirmed and imported! {result['inserted_count']} scores added, {result['updated_count']} updated, {result.get('player_inserted_count', 0)} player stats added.",
        "success"
    )
    for warning in result.get("warnings", []):
        flash(warning, "warning")
    return redirect(url_for("admin.leaderboard", tournament_id=tournament_id))
