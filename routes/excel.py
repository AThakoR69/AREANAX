import os
from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file, session
from utils.db import query_db
from utils.helper import admin_required, log_admin_activity
from utils.excel_export import export_registered_teams, export_leaderboard_excel, generate_match_score_template
from utils.excel_import import parse_score_rows, rows_from_form, save_score_rows
from utils.validation import allowed_file, sanitize_filename_secure
from models import Tournament, Match, Team
from config import Config

excel_bp = Blueprint("excel", __name__, url_prefix="/admin/excel")


@excel_bp.route("/upload-scores", methods=["GET", "POST"])
@admin_required
def upload_scores():
    from models import AdminAssignment
    admin_role = session.get("admin_role", "admin")
    admin_id = session.get("admin_id")

    if admin_role == "superadmin":
        tournaments = Tournament.get_all()
    else:
        tournaments = AdminAssignment.get_assigned_tournaments(admin_id)

    selected_tourney_id = request.args.get("tournament_id", type=int)
    if not selected_tourney_id and tournaments:
        selected_tourney_id = tournaments[0]["id"]

    if selected_tourney_id and not AdminAssignment.can_manage_tournament(admin_id, admin_role, selected_tourney_id):
        flash("Access denied. You are not assigned to manage this tournament.", "danger")
        return redirect(url_for("admin.dashboard"))

    matches = Match.get_by_tournament(selected_tourney_id) if selected_tourney_id else []

    if request.method == "POST":
        try:
            tournament_id = int(request.form.get("tournament_id") or 0)
            match_id = int(request.form.get("match_id") or 0)
        except (TypeError, ValueError):
            flash("Select a tournament and a match before uploading.", "danger")
            return redirect(url_for("excel.upload_scores"))

        if not AdminAssignment.can_manage_tournament(admin_id, admin_role, tournament_id):
            flash("Access denied. You cannot upload scores for this tournament.", "danger")
            return redirect(url_for("admin.dashboard"))

        if "excel_file" not in request.files:
            flash("Please select an Excel file (.xlsx, .xls, .csv).", "danger")
            return redirect(url_for("excel.upload_scores", tournament_id=tournament_id))

        file = request.files["excel_file"]
        if file.filename == "" or not allowed_file(file.filename, Config.ALLOWED_EXCEL_EXTENSIONS):
            flash("Invalid file format. Please upload a valid Excel or CSV file.", "danger")
            return redirect(url_for("excel.upload_scores", tournament_id=tournament_id))

        os.makedirs(Config.EXCEL_IMPORT_DIR, exist_ok=True)
        filename = sanitize_filename_secure(file.filename, prefix="scores")
        save_path = os.path.join(Config.EXCEL_IMPORT_DIR, filename)
        file.save(save_path)

        parsed = parse_score_rows(save_path, tournament_id, match_id)
        matches = Match.get_by_tournament(tournament_id)
        selected_tournament = Tournament.get_by_id(tournament_id)
        selected_match = Match.get_by_id(match_id)
        registered_teams = query_db("SELECT id, team_name FROM teams WHERE tournament_id = %s", (tournament_id,)) or []
        return render_template(
            "admin/upload_excel.html",
            tournaments=tournaments,
            selected_tourney_id=tournament_id,
            selected_tournament=selected_tournament,
            selected_match_id=match_id,
            selected_match=selected_match,
            matches=matches,
            registered_teams=registered_teams,
            preview_mode=True,
            preview_rows=parsed["rows"],
            preview_errors=parsed["errors"],
            preview_warnings=parsed["warnings"],
        )

    return render_template(
        "admin/upload_excel.html",
        tournaments=tournaments,
        selected_tourney_id=selected_tourney_id,
        selected_match_id=None,
        matches=matches,
        preview_mode=False,
        preview_rows=[],
        preview_errors=[],
        preview_warnings=[],
    )


@excel_bp.route("/confirm-scores", methods=["POST"])
@admin_required
def confirm_scores():
    from models import AdminAssignment
    admin_role = session.get("admin_role", "admin")
    admin_id = session.get("admin_id")

    try:
        tournament_id = int(request.form.get("tournament_id") or 0)
        match_id = int(request.form.get("match_id") or 0)
    except (TypeError, ValueError):
        flash("Select a tournament and a match before confirming.", "danger")
        return redirect(url_for("excel.upload_scores"))

    if not AdminAssignment.can_manage_tournament(admin_id, admin_role, tournament_id):
        flash("Access denied. You cannot manage scores for this tournament.", "danger")
        return redirect(url_for("admin.dashboard"))

    rows = rows_from_form(request.form)
    result = save_score_rows(rows, tournament_id, match_id)
    if not result["success"]:
        for err in result["errors"]:
            flash(err, "danger")
        tournaments = Tournament.get_all()
        selected_tournament = Tournament.get_by_id(tournament_id)
        selected_match = Match.get_by_id(match_id)
        return render_template(
            "admin/upload_excel.html",
            tournaments=tournaments,
            selected_tourney_id=tournament_id,
            selected_tournament=selected_tournament,
            selected_match_id=match_id,
            selected_match=selected_match,
            matches=Match.get_by_tournament(tournament_id),
            preview_mode=True,
            preview_rows=rows,
            preview_errors=result["errors"],
            preview_warnings=result["warnings"],
        )

    log_admin_activity(
        "Excel Score Import",
        "Excel",
        f"Imported scores for Match #{match_id} (Added: {result['inserted_count']}, Updated: {result['updated_count']})"
    )
    flash(
        f"Results saved. {result['inserted_count']} team scores added, {result['updated_count']} updated, "
        f"{result['player_inserted_count']} player statistic rows written.",
        "success"
    )
    for warning in result["warnings"]:
        flash(warning, "warning")
    return redirect(url_for("admin.leaderboard", tournament_id=tournament_id))


@excel_bp.route("/export-teams/<int:tournament_id>")
@admin_required
def export_teams(tournament_id):
    filepath = export_registered_teams(tournament_id)
    if os.path.exists(filepath):
        log_admin_activity("Export Teams Excel", "Excel", f"Exported teams for Tourney #{tournament_id}")
        return send_file(
            filepath,
            as_attachment=True,
            download_name=f"registered_teams_tournament_{tournament_id}.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
    flash("Error exporting teams file.", "danger")
    return redirect(url_for("admin.tournaments"))


@excel_bp.route("/export-leaderboard/<int:tournament_id>")
@admin_required
def export_leaderboard(tournament_id):
    filepath = export_leaderboard_excel(tournament_id)
    if os.path.exists(filepath):
        return send_file(
            filepath,
            as_attachment=True,
            download_name=f"leaderboard_tournament_{tournament_id}.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
    flash("Error exporting leaderboard file.", "danger")
    return redirect(url_for("admin.leaderboard", tournament_id=tournament_id))


@excel_bp.route("/download-template")
@admin_required
def download_template():
    import re
    tournament_id = request.args.get("tournament_id", type=int)
    filepath = generate_match_score_template(tournament_id=tournament_id)
    download_name = "ArenaX_Blank_Score_Template.xlsx"
    if tournament_id:
        tourney = Tournament.get_by_id(tournament_id)
        if tourney:
            safe_title = re.sub(r"[^a-zA-Z0-9_\-]", "_", tourney["title"])
            download_name = f"ArenaX_Template_{safe_title}_T{tournament_id}.xlsx"
    return send_file(
        filepath,
        as_attachment=True,
        download_name=download_name,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


@excel_bp.route("/export-match/<int:match_id>")
@admin_required
def export_match(match_id):
    """Export actual saved match results as a re-importable 15-column Excel file."""
    from utils.excel_export import export_match_scores_excel
    filepath = export_match_scores_excel(match_id)
    if os.path.exists(filepath):
        log_admin_activity("Export Match Scores", "Excel", f"Exported scores for Match #{match_id}")
        return send_file(
            filepath,
            as_attachment=True,
            download_name=f"match_{match_id}_scores.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
    flash("Error exporting match scores.", "danger")
    return redirect(url_for("admin.leaderboard"))
