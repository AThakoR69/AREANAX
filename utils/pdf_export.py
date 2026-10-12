import os
from config import Config
from utils.db import query_db
from utils.logger import app_logger, error_logger

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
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
