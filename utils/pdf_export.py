import os
import uuid
from datetime import datetime
from config import Config
from utils.db import query_db, execute_db
from utils.logger import app_logger, error_logger

try:
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False


def export_leaderboard_pdf(tournament_id: int) -> str:
    """
    Generates a PDF match standings report for a tournament.
    """
    os.makedirs(Config.PDF_EXPORT_DIR, exist_ok=True)
    filename = f"leaderboard_tournament_{tournament_id}.pdf"
    filepath = os.path.join(Config.PDF_EXPORT_DIR, filename)

    if not REPORTLAB_AVAILABLE:
        # Create plain fallback document
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(f"ArenaX Leaderboard Export - Tournament #{tournament_id}\n")
        return filepath

    try:
        tournament = query_db("SELECT title, game, match_date FROM tournaments WHERE id = %s", (tournament_id,), one=True)
        title = tournament["title"] if tournament else f"Tournament #{tournament_id}"
        game = tournament["game"] if tournament else "Esports"

        standings = query_db(
            """
            SELECT 
                l.final_rank,
                t.team_name,
                l.matches_played,
                l.total_kills,
                l.total_kill_points,
                l.total_rank_points,
                l.total_points
            FROM leaderboard l
            JOIN teams t ON l.team_id = t.id
            WHERE l.tournament_id = %s
            ORDER BY l.final_rank ASC, l.total_points DESC
            """,
            (tournament_id,)
        )

        doc = SimpleDocTemplate(filepath, pagesize=letter, rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            name="CyberTitle",
            parent=styles["Heading1"],
            fontSize=20,
            leading=24,
            textColor=colors.HexColor("#0B0D17"),
            alignment=1
        )
        subtitle_style = ParagraphStyle(
            name="CyberSubtitle",
            parent=styles["Normal"],
            fontSize=11,
            textColor=colors.HexColor("#7C3AED"),
            alignment=1
        )

        elements = []
        elements.append(Paragraph(f"<b>ARENAX ESPORTS — OFFICIAL LEADERBOARD</b>", title_style))
        elements.append(Paragraph(f"Tournament: {title} | Game: {game} | Date: {tournament.get('match_date', 'N/A')}", subtitle_style))
        elements.append(Spacer(1, 20))

        # Table data
        table_data = [
            ["Rank", "Team Name", "Matches", "Kills", "Kill Pts", "Rank Pts", "Total Points"]
        ]

        for row in standings:
            table_data.append([
                f"#{row['final_rank']}",
                row["team_name"],
                str(row["matches_played"]),
                str(row["total_kills"]),
                str(row["total_kill_points"]),
                str(row["total_rank_points"]),
                str(row["total_points"])
            ])

        t = Table(table_data, colWidths=[50, 150, 60, 60, 60, 60, 80])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F2937")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#FFFFFF")),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 10),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
            ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F9FAFB")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E5E7EB")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#FFFFFF"), colors.HexColor("#F3F4F6")]),
            ("TEXTCOLOR", (0, 1), (0, -1), colors.HexColor("#7C3AED")),
            ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
        ]))

        elements.append(t)
        elements.append(Spacer(1, 25))
        footer_style = ParagraphStyle(name="Footer", fontSize=9, textColor=colors.HexColor("#9CA3AF"), alignment=1)
        elements.append(Paragraph("Generated automatically by ArenaX Tournament Management System.", footer_style))

        doc.build(elements)
        app_logger.info(f"Generated leaderboard PDF at {filepath}")
        return filepath
    except Exception as e:
        error_logger.error(f"Failed to generate leaderboard PDF: {e}")
        return ""


def generate_winner_certificate(tournament_id: int, team_id: int) -> str:
    """
    Generates a professional winner certificate PDF for the first-place team.
    Only generates when tournament results are finalized.
    Embeds team logo, winner details, unique certificate UID, and records in database.
    """
    os.makedirs(Config.CERTIFICATE_DIR, exist_ok=True)

    tournament = query_db(
        "SELECT * FROM tournaments WHERE id = %s",
        (tournament_id,),
        one=True
    )

    if not tournament:
        error_logger.error(f"Tournament {tournament_id} not found for certificate generation")
        return ""

    # Check if results are finalized
    if not tournament.get("results_finalized") and tournament.get("status") != "Completed":
        error_logger.error(f"Tournament {tournament_id} results not finalized - cannot generate certificate")
        return ""

    team = query_db(
        "SELECT * FROM teams WHERE id = %s",
        (team_id,),
        one=True
    )

    if not team:
        error_logger.error(f"Team {team_id} not found for certificate generation")
        return ""

    # Verify this is the winning team (rank 1)
    leaderboard = query_db(
        "SELECT * FROM leaderboard WHERE tournament_id = %s AND team_id = %s",
        (tournament_id, team_id),
        one=True
    )

    if not leaderboard or leaderboard.get("final_rank") != 1:
        error_logger.error(f"Team {team_id} is not the winner (rank: {leaderboard.get('final_rank') if leaderboard else 'N/A'})")
        return ""

    # Check if active certificate already exists
    existing_cert = query_db(
        "SELECT * FROM winner_certificates WHERE tournament_id = %s AND team_id = %s AND status = 'Active' ORDER BY id DESC LIMIT 1",
        (tournament_id, team_id),
        one=True
    )
    if existing_cert and existing_cert.get("file_name"):
        cert_path = os.path.join(Config.CERTIFICATE_DIR, existing_cert["file_name"])
        if os.path.exists(cert_path):
            return cert_path

    if not REPORTLAB_AVAILABLE:
        error_logger.error("ReportLab not available for certificate generation")
        return ""

    try:
        unique_id = f"AX-CERT-{str(uuid.uuid4())[:8].upper()}"
        filename = f"certificate_{tournament_id}_{team_id}_{unique_id}.pdf"
        filepath = os.path.join(Config.CERTIFICATE_DIR, filename)

        doc = SimpleDocTemplate(filepath, pagesize=A4, rightMargin=54, leftMargin=54, topMargin=54, bottomMargin=54)
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            name="CertTitle",
            parent=styles["Heading1"],
            fontSize=32,
            leading=38,
            textColor=colors.HexColor("#0B0D17"),
            alignment=1,
            spaceAfter=15
        )

        subtitle_style = ParagraphStyle(
            name="CertSubtitle",
            parent=styles["Heading2"],
            fontSize=20,
            leading=26,
            textColor=colors.HexColor("#7C3AED"),
            alignment=1,
            spaceAfter=20
        )

        body_style = ParagraphStyle(
            name="CertBody",
            parent=styles["Normal"],
            fontSize=14,
            leading=20,
            textColor=colors.HexColor("#334155"),
            alignment=1,
            spaceAfter=15
        )

        elements = []

        # Header branding
        elements.append(Paragraph("<b>ARENAX ESPORTS PLATFORM</b>", title_style))
        elements.append(Paragraph("<b>OFFICIAL CHAMPIONSHIP CERTIFICATE</b>", subtitle_style))
        elements.append(Spacer(1, 15))

        # Team Logo if available
        logo_img_name = team.get("logo_image")
        logo_path = None
        if logo_img_name and logo_img_name != Config.DEFAULT_TEAM_LOGO:
            candidate = os.path.join(Config.TEAM_UPLOAD_DIR, logo_img_name)
            if os.path.exists(candidate):
                logo_path = candidate
        if not logo_path:
            def_cand = os.path.join(Config.BASE_DIR, "static", "images", Config.DEFAULT_TEAM_LOGO)
            if os.path.exists(def_cand):
                logo_path = def_cand

        if logo_path and os.path.exists(logo_path):
            try:
                elements.append(Image(logo_path, width=1.1*inch, height=1.1*inch))
                elements.append(Spacer(1, 12))
            except Exception:
                pass

        # Award declaration
        elements.append(Paragraph("<b>This prestigious certificate is proudly awarded to</b>", body_style))

        # Winning Team Name
        team_name_style = ParagraphStyle(
            name="TeamName",
            parent=styles["Heading1"],
            fontSize=28,
            leading=34,
            textColor=colors.HexColor("#0f172a"),
            alignment=1,
            spaceAfter=10
        )
        elements.append(Paragraph(f"<b>{team['team_name']}</b>", team_name_style))
        elements.append(Spacer(1, 15))

        # Tournament Details
        elements.append(Paragraph("<b>for achieving 1st Place &amp; Championship Honors in</b>", body_style))

        tournament_style = ParagraphStyle(
            name="TournamentName",
            parent=styles["Heading2"],
            fontSize=18,
            leading=24,
            textColor=colors.HexColor("#2563eb"),
            alignment=1,
            spaceAfter=20
        )
        elements.append(Paragraph(f"<b>{tournament['title']}</b>", tournament_style))
        elements.append(Spacer(1, 15))

        # Stats Table
        details_data = [
            ["Game Title:", tournament["game"], "Completion Date:", str(tournament.get("match_date", "N/A"))],
            ["Official Rank:", "CHAMPION (#1)", "Cumulative Points:", str(leaderboard.get("total_points", 0))],
            ["Captain / IGL:", team.get("leader_name", "N/A"), "Certificate UID:", unique_id]
        ]

        details_table = Table(details_data, colWidths=[1.5*inch, 2.0*inch, 1.5*inch, 2.0*inch])
        details_table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#64748b")),
            ("TEXTCOLOR", (2, 0), (2, -1), colors.HexColor("#64748b")),
            ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#0f172a")),
            ("TEXTCOLOR", (3, 0), (3, -1), colors.HexColor("#0f172a")),
            ("FONTNAME", (1, 0), (1, -1), "Helvetica-Bold"),
            ("FONTNAME", (3, 0), (3, -1), "Helvetica-Bold"),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ]))
        elements.append(details_table)
        elements.append(Spacer(1, 30))

        # Signature Area
        sig_data = [
            ["", "____________________________\nTournament Director\nArenaX Esports Commission"]
        ]
        sig_table = Table(sig_data, colWidths=[4.0*inch, 3.0*inch])
        sig_table.setStyle(TableStyle([
            ("ALIGN", (1, 0), (1, 0), "CENTER"),
            ("FONTNAME", (1, 0), (1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (1, 0), (1, 0), 9),
            ("TEXTCOLOR", (1, 0), (1, 0), colors.HexColor("#334155")),
        ]))
        elements.append(sig_table)
        elements.append(Spacer(1, 20))

        # Footer
        footer_style = ParagraphStyle(
            name="Footer",
            fontSize=9,
            textColor=colors.HexColor("#94a3b8"),
            alignment=1
        )
        elements.append(Paragraph(
            f"Issued on {datetime.now().strftime('%B %d, %Y')} | ArenaX Esports Portal &bull; Compete. Conquer. Become Legend.",
            footer_style
        ))

        doc.build(elements)

        # Record in database
        try:
            execute_db(
                """
                INSERT INTO winner_certificates (certificate_uid, tournament_id, team_id, file_name, status, generated_at)
                VALUES (%s, %s, %s, %s, 'Active', NOW())
                """,
                (unique_id, tournament_id, team_id, filename)
            )
        except Exception as dbe:
            error_logger.warning(f"Could not record certificate in database: {dbe}")

        app_logger.info(f"Generated winner certificate at {filepath}")
        return filepath

    except Exception as e:
        error_logger.error(f"Failed to generate winner certificate: {e}")
        return ""
