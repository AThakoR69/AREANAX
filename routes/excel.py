import os
from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file
from utils.helper import admin_required, log_admin_activity
from utils.excel_export import export_registered_teams, export_leaderboard_excel, generate_match_score_template
from utils.excel_import import import_match_scores_from_excel
from utils.validation import allowed_file, sanitize_filename_secure
from models import Tournament, Match
from config import Config

excel_bp = Blueprint("excel", __name__, url_prefix="/admin/excel")


@excel_bp.route("/upload-scores", methods=["GET", "POST"])
@admin_required
def upload_scores():
    tournaments = Tournament.get_all()
    selected_tourney_id = request.args.get("tournament_id", type=int)
    if not selected_tourney_id and tournaments:
        selected_tourney_id = tournaments[0]["id"]

    matches = Match.get_by_tournament(selected_tourney_id) if selected_tourney_id else []

    if request.method == "POST":
        tournament_id = int(request.form.get("tournament_id"))
        match_id = int(request.form.get("match_id"))

        if "excel_file" not in request.files:
            flash("Please select an Excel file (.xlsx, .xls, .csv).", "danger")
            return redirect(request.url)

        file = request.files["excel_file"]
        if file.filename == "" or not allowed_file(file.filename, Config.ALLOWED_EXCEL_EXTENSIONS):
            flash("Invalid file format. Please upload a valid Excel or CSV file.", "danger")
            return redirect(request.url)

        os.makedirs(Config.EXCEL_IMPORT_DIR, exist_ok=True)
        filename = sanitize_filename_secure(file.filename, prefix="scores")
        save_path = os.path.join(Config.EXCEL_IMPORT_DIR, filename)
        file.save(save_path)

        result = import_match_scores_from_excel(save_path, tournament_id, match_id)

        if result["success"]:
            log_admin_activity(
                "Excel Score Import",
                "Excel",
                f"Imported scores for Match #{match_id} (Added: {result['inserted_count']}, Updated: {result['updated_count']})"
            )
            flash(
                f"Excel imported successfully! {result['inserted_count']} scores added, {result['updated_count']} updated. Leaderboard updated live.",
                "success"
            )
            if result["warnings"]:
                for w in result["warnings"]:
                    flash(w, "warning")
            return redirect(url_for("admin.leaderboard", tournament_id=tournament_id))
        else:
            for err in result["errors"]:
                flash(err, "danger")

    return render_template(
        "admin/upload_excel.html",
        tournaments=tournaments,
        selected_tourney_id=selected_tourney_id,
        matches=matches
    )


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
    filepath = generate_match_score_template()
    return send_file(
        filepath,
        as_attachment=True,
        download_name="match_scores_sample_template.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
