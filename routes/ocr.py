import os
from flask import Blueprint, render_template, request, redirect, url_for, flash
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
    tournaments = Tournament.get_all()
    selected_tourney_id = request.args.get("tournament_id", type=int)
    if not selected_tourney_id and tournaments:
        selected_tourney_id = tournaments[0]["id"]

    matches = Match.get_by_tournament(selected_tourney_id) if selected_tourney_id else []

    if request.method == "POST":
        tournament_id = int(request.form.get("tournament_id"))
        match_id = int(request.form.get("match_id"))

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
        log_admin_activity("OCR Processed", "OCR", f"Extracted {len(extracted_data)} lines from {filename}")

        return render_template(
            "admin/upload_ocr.html",
            tournaments=tournaments,
            selected_tourney_id=tournament_id,
            matches=matches,
            selected_match_id=match_id,
            extracted_data=extracted_data,
            screenshot_file=filename,
            preview_mode=True
        )

    return render_template(
        "admin/upload_ocr.html",
        tournaments=tournaments,
        selected_tourney_id=selected_tourney_id,
        matches=matches,
        preview_mode=False
    )


@ocr_bp.route("/confirm-import", methods=["POST"])
@admin_required
def confirm_ocr_import():
    tournament_id = int(request.form.get("tournament_id"))
    match_id = int(request.form.get("match_id"))

    ranks = request.form.getlist("rank[]")
    teams = request.form.getlist("team_name[]")
    kills = request.form.getlist("kills[]")

    data = []
    for r, t, k in zip(ranks, teams, kills):
        if t.strip():
            try:
                data.append({
                    "rank": int(r),
                    "team_name": t.strip(),
                    "kills": int(k)
                })
            except ValueError:
                pass

    if not data:
        flash("No valid score rows found to import.", "warning")
        return redirect(url_for("ocr.upload_ocr"))

    # Export to match_result.xlsx
    excel_file = export_ocr_preview_to_excel(data, f"ocr_match_{match_id}_result.xlsx")

    # Run standard Excel import pipeline
    result = import_match_scores_from_excel(excel_file, tournament_id, match_id)

    log_admin_activity(
        "OCR Confirmed & Imported",
        "OCR",
        f"Saved {result['inserted_count']} scores into Match #{match_id}"
    )
    flash(
        f"OCR results confirmed and imported! {result['inserted_count']} scores added, {result['updated_count']} updated.",
        "success"
    )
    return redirect(url_for("admin.leaderboard", tournament_id=tournament_id))
