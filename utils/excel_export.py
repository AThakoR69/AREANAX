import os
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from utils.db import query_db
from config import Config
from utils.logger import app_logger, error_logger


def get_header_style():
    """Returns neon cyberpunk styling for Excel headers."""
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1F2937", end_color="1F2937", fill_type="solid")
    center_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    thin_border = Border(
        left=Side(style="thin", color="374151"),
        right=Side(style="thin", color="374151"),
        top=Side(style="thin", color="374151"),
        bottom=Side(style="thin", color="374151")
    )
    return header_font, header_fill, center_align, thin_border


def export_registered_teams(tournament_id: int) -> str:
    """
    Exports all registered teams and their player rosters for a tournament into an .xlsx file.
    Returns the relative or absolute filepath.
    """
    os.makedirs(Config.EXCEL_EXPORT_DIR, exist_ok=True)
    filename = f"registered_teams_tournament_{tournament_id}.xlsx"
    filepath = os.path.join(Config.EXCEL_EXPORT_DIR, filename)

    # Fetch tournament info
    tournament = query_db("SELECT title, game FROM tournaments WHERE id = %s", (tournament_id,), one=True)
    tourney_title = tournament["title"] if tournament else f"Tournament #{tournament_id}"

    # Fetch teams and players
    teams = query_db(
        """
        SELECT id, team_name, leader_name, leader_email, leader_uid, leader_phone, registration_status, payment_status, created_at
        FROM teams
        WHERE tournament_id = %s
        ORDER BY id ASC
        """,
        (tournament_id,)
    )

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Registered Teams"

    # Title Banner
    ws.merge_cells("A1:H1")
    title_cell = ws["A1"]
    title_cell.value = f"ArenaX — {tourney_title} (Registered Teams Roster)"
    title_cell.font = Font(name="Calibri", size=14, bold=True, color="00F0FF")
    title_cell.fill = PatternFill(start_color="0B0D17", end_color="0B0D17", fill_type="solid")
    title_cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 35

    # Headers
    headers = [
        "Team ID", "Team Name", "Leader Name", "Leader Email",
        "Leader In-Game UID", "Contact No.", "Status", "Roster (Players & UIDs)"
    ]
    ws.append([]) # Row 2 empty spacer
    ws.append(headers) # Row 3

    h_font, h_fill, h_align, h_border = get_header_style()
    ws.row_dimensions[3].height = 25

    for col_num in range(1, len(headers) + 1):
        cell = ws.cell(row=3, column=col_num)
        cell.font = h_font
        cell.fill = h_fill
        cell.alignment = h_align
        cell.border = h_border

    # Data Rows
    row_idx = 4
    for team in teams:
        # Fetch players
        players = query_db(
            "SELECT player_name, in_game_uid, player_role FROM team_players WHERE team_id = %s",
            (team["id"],)
        )
        roster_str = ", ".join([f"{p['player_name']} ({p['in_game_uid']} - {p['player_role']})" for p in players])

        row_data = [
            team["id"],
            team["team_name"],
            team["leader_name"],
            team["leader_email"],
            team["leader_uid"],
            team["leader_phone"],
            team["registration_status"],
            roster_str or "No squad details"
        ]
        ws.append(row_data)

        for col_num in range(1, len(row_data) + 1):
            cell = ws.cell(row=row_idx, column=col_num)
            cell.alignment = Alignment(vertical="center")
            cell.border = h_border

        row_idx += 1

    # Auto-adjust column widths
    column_widths = {
        "A": 10, "B": 22, "C": 18, "D": 25, "E": 20, "F": 16, "G": 14, "H": 45
    }
    for col, width in column_widths.items():
        ws.column_dimensions[col].width = width

    wb.save(filepath)
    app_logger.info(f"Exported registered teams to {filepath}")
    return filepath


def export_leaderboard_excel(tournament_id: int) -> str:
    """
    Exports the tournament aggregated standings to an .xlsx file.
    """
    os.makedirs(Config.EXCEL_EXPORT_DIR, exist_ok=True)
    filename = f"leaderboard_tournament_{tournament_id}.xlsx"
    filepath = os.path.join(Config.EXCEL_EXPORT_DIR, filename)

    tournament = query_db("SELECT title FROM tournaments WHERE id = %s", (tournament_id,), one=True)
    title = tournament["title"] if tournament else f"Tournament #{tournament_id}"

    leaderboard_data = query_db(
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

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Standings"

    ws.merge_cells("A1:G1")
    t_cell = ws["A1"]
    t_cell.value = f"ArenaX Leaderboard — {title}"
    t_cell.font = Font(name="Calibri", size=14, bold=True, color="A855F7")
    t_cell.fill = PatternFill(start_color="0B0D17", end_color="0B0D17", fill_type="solid")
    t_cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 35

    headers = ["Rank", "Team Name", "Matches Played", "Total Kills", "Kill Points", "Rank Points", "Total Points"]
    ws.append([])
    ws.append(headers)

    h_font, h_fill, h_align, h_border = get_header_style()
    ws.row_dimensions[3].height = 25

    for col_num in range(1, len(headers) + 1):
        cell = ws.cell(row=3, column=col_num)
        cell.font = h_font
        cell.fill = h_fill
        cell.alignment = h_align
        cell.border = h_border

    row_idx = 4
    for row in leaderboard_data:
        row_data = [
            f"#{row['final_rank']}",
            row["team_name"],
            row["matches_played"],
            row["total_kills"],
            row["total_kill_points"],
            row["total_rank_points"],
            row["total_points"]
        ]
        ws.append(row_data)
        for col_num in range(1, len(row_data) + 1):
            cell = ws.cell(row=row_idx, column=col_num)
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = h_border
        row_idx += 1

    for col in ["A", "B", "C", "D", "E", "F", "G"]:
        ws.column_dimensions[col].width = 18

    wb.save(filepath)
    return filepath


def generate_match_score_template(output_path: str = None) -> str:
    """Generates an empty sample template Excel file for admin match score imports."""
    os.makedirs(Config.EXCEL_EXPORT_DIR, exist_ok=True)
    if not output_path:
        output_path = os.path.join(Config.EXCEL_EXPORT_DIR, "match_scores_template.xlsx")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Match Scores"

    headers = ["Team Name", "Rank", "Kills"]
    ws.append(headers)

    # Sample rows for guide
    ws.append(["GodLike Cyber", 1, 12])
    ws.append(["Soul Warriors", 2, 8])
    ws.append(["Hydra Elite", 3, 5])
    ws.append(["Team XSpark", 4, 3])

    h_font, h_fill, h_align, h_border = get_header_style()
    for col_num in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_num)
        cell.font = h_font
        cell.fill = h_fill
        cell.alignment = h_align

    ws.column_dimensions["A"].width = 25
    ws.column_dimensions["B"].width = 12
    ws.column_dimensions["C"].width = 12

    wb.save(output_path)
    return output_path
