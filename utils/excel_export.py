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

    tournament = query_db("SELECT title, game FROM tournaments WHERE id = %s", (tournament_id,), one=True)
    title = tournament["title"] if tournament else f"Tournament #{tournament_id}"
    game = tournament["game"] if tournament else "BGMI"
    from utils.games import get_game_winner_term, format_game_wins
    winner_term = get_game_winner_term(game)

    leaderboard_data = query_db(
        """
        SELECT 
            l.final_rank,
            t.team_name,
            COALESCE((
                SELECT COUNT(ms.id)
                FROM match_scores ms
                WHERE ms.tournament_id = l.tournament_id
                  AND ms.team_id = l.team_id
                  AND ms.rank = 1
            ), 0) AS wins,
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

    ws.merge_cells("A1:H1")
    t_cell = ws["A1"]
    t_cell.value = f"ArenaX Leaderboard — {title}"
    t_cell.font = Font(name="Calibri", size=14, bold=True, color="A855F7")
    t_cell.fill = PatternFill(start_color="0B0D17", end_color="0B0D17", fill_type="solid")
    t_cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 35

    headers = ["Rank", "Team Name", f"Wins ({winner_term})", "Matches Played", "Total Kills", "Kill Points", "Rank Points", "Total Points"]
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
        w_count = int(row.get("wins") or 0)
        row_data = [
            f"#{row['final_rank']}",
            row["team_name"],
            format_game_wins(game, w_count),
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

    for col in ["A", "B", "C", "D", "E", "F", "G", "H"]:
        ws.column_dimensions[col].width = 18

    wb.save(filepath)
    return filepath


SCORE_TEMPLATE_HEADERS = [
    "Rank",
    "Team Name",
    "Team Kills",
    "Player 1",
    "Player 1 Kills",
    "Player 1 Damage",
    "Player 2",
    "Player 2 Kills",
    "Player 2 Damage",
    "Player 3",
    "Player 3 Kills",
    "Player 3 Damage",
    "Player 4",
    "Player 4 Kills",
    "Player 4 Damage",
]


def generate_match_score_template(tournament_id: int = None, output_path: str = None) -> str:
    """
    Generate an upgraded 15-column match score Excel template.
    If tournament_id is provided, dynamically populates registered teams and their
    roster player names (Columns B, D, G, J, M).
    Columns A (Rank), C (Team Kills), E/H/K/N (Player 1-4 Kills), and F/I/L/O (Player 1-4 Damage)
    are left blank for manual entry by the Admin.
    """
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.utils import get_column_letter

    # Support legacy calling convention where output_path was the first argument
    if isinstance(tournament_id, str) and output_path is None:
        output_path = tournament_id
        tournament_id = None

    os.makedirs(Config.EXCEL_EXPORT_DIR, exist_ok=True)
    if not output_path:
        suffix = f"_tourney_{tournament_id}" if tournament_id else ""
        output_path = os.path.join(Config.EXCEL_EXPORT_DIR, f"match_scores_template{suffix}.xlsx")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Match Scores"
    headers = SCORE_TEMPLATE_HEADERS
    ws.append(headers)

    # Fetch registered teams and players for the tournament if provided
    teams = []
    if tournament_id:
        teams = query_db(
            """
            SELECT id, team_name
            FROM teams
            WHERE tournament_id = %s
            ORDER BY id ASC
            """,
            (tournament_id,)
        ) or []

    if teams:
        for team in teams:
            players = query_db(
                "SELECT player_name FROM team_players WHERE team_id = %s ORDER BY id ASC",
                (team["id"],)
            ) or []
            p1_name = players[0]["player_name"] if len(players) > 0 else None
            p2_name = players[1]["player_name"] if len(players) > 1 else None
            p3_name = players[2]["player_name"] if len(players) > 2 else None
            p4_name = players[3]["player_name"] if len(players) > 3 else None

            row_data = [
                None,               # A: Rank (blank for manual admin entry)
                team["team_name"],  # B: Team Name (dynamically filled)
                None,               # C: Team Kills (blank for manual admin entry)
                p1_name,            # D: Player 1 (dynamically filled)
                None,               # E: Player 1 Kills (blank for manual admin entry)
                None,               # F: Player 1 Damage (blank for manual admin entry)
                p2_name,            # G: Player 2 (dynamically filled)
                None,               # H: Player 2 Kills (blank for manual admin entry)
                None,               # I: Player 2 Damage (blank for manual admin entry)
                p3_name,            # J: Player 3 (dynamically filled)
                None,               # K: Player 3 Kills (blank for manual admin entry)
                None,               # L: Player 3 Damage (blank for manual admin entry)
                p4_name,            # M: Player 4 (dynamically filled)
                None,               # N: Player 4 Kills (blank for manual admin entry)
                None,               # O: Player 4 Damage (blank for manual admin entry)
            ]
            ws.append(row_data)
        total_data_rows = len(teams)
    else:
        # If no tournament or no teams registered, provide 20 blank rows (Rank left blank)
        total_data_rows = 20
        for _ in range(total_data_rows):
            ws.append([None] * len(headers))

    h_font, h_fill, h_align, h_border = get_header_style()
    ws.row_dimensions[1].height = 28
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"

    for col_num in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_num)
        cell.font = h_font
        cell.fill = h_fill
        cell.alignment = h_align
        cell.border = h_border

    body_center = Alignment(horizontal="center", vertical="center")
    body_left = Alignment(horizontal="left", vertical="center")

    for row_idx in range(2, total_data_rows + 2):
        ws.row_dimensions[row_idx].height = 22
        for col_num in range(1, len(headers) + 1):
            cell = ws.cell(row=row_idx, column=col_num)
            cell.border = h_border
            # Columns B, D, G, J, M (Names: col 2, 4, 7, 10, 13) aligned left; others aligned center
            if col_num in (2, 4, 7, 10, 13):
                cell.alignment = body_left
            else:
                cell.alignment = body_center

    widths = {
        "A": 10, "B": 24, "C": 14,
        "D": 18, "E": 15, "F": 16,
        "G": 18, "H": 15, "I": 16,
        "J": 18, "K": 15, "L": 16,
        "M": 18, "N": 15, "O": 16,
    }
    for col, width in widths.items():
        ws.column_dimensions[col].width = width

    # Numeric validation for Rank (col A: whole number >= 1)
    rank_check = DataValidation(type="whole", operator="greaterThanOrEqual", formula1="1", allow_blank=True)
    rank_check.error = "Rank must be a whole number of 1 or greater."
    rank_check.errorTitle = "Invalid Rank"
    rank_check.add(f"A2:A{total_data_rows + 1}")
    ws.add_data_validation(rank_check)

    # Numeric validation for Team Kills (col C), Player Kills (E, H, K, N), Damage (F, I, L, O)
    num_check = DataValidation(type="whole", operator="greaterThanOrEqual", formula1="0", allow_blank=True)
    num_check.error = "Enter a whole number of 0 or greater, or leave blank."
    num_check.errorTitle = "Invalid Number"
    for col_letter in ("C", "E", "F", "H", "I", "K", "L", "N", "O"):
        num_check.add(f"{col_letter}2:{col_letter}{total_data_rows + 1}")
    ws.add_data_validation(num_check)

    guide = wb.create_sheet("Instructions")
    guide["A1"] = "ArenaX Match Score Excel Template (15-Column Format)"
    guide["A1"].font = Font(name="Calibri", size=16, bold=True, color="FFFFFF")
    guide["A1"].fill = PatternFill(start_color="111827", end_color="111827", fill_type="solid")
    guide.merge_cells("A1:B1")
    guide.row_dimensions[1].height = 28

    notes = [
        ("Sheet", "Enter results only on the 'Match Scores' worksheet. Do not rename or reorder the 15 header columns."),
        ("Rank", "Manually enter the actual match rank achieved by each team (e.g. 1, 2, 3...). Left blank by default."),
        ("Team Name", "Populated with the official registered team name. Do not change."),
        ("Team Kills", "Total squad kills achieved by the team in this match."),
        ("Player Names", "Populated with registered player IGNs for each squad (Columns D, G, J, M). Do not edit."),
        ("Player Kills", "Enter individual recorded kills for each player (Columns E, H, K, N). Leave blank if unrecorded."),
        ("Player Damage", "Enter individual recorded damage for each player (Columns F, I, L, O). Leave blank if unrecorded."),
        ("Sorting", "Teams are automatically sorted in ascending order of Rank upon upload."),
        ("Backward Compatibility", "Previous 11-column templates continue to be supported seamlessly by the import system."),
    ]
    guide["A3"] = "Column / Topic"
    guide["B3"] = "Instructions"
    for col in ("A", "B"):
        guide[f"{col}3"].font = h_font
        guide[f"{col}3"].fill = h_fill
    for offset, (topic, text) in enumerate(notes, start=4):
        guide[f"A{offset}"] = topic
        guide[f"B{offset}"] = text
        guide[f"B{offset}"].alignment = Alignment(wrap_text=True, vertical="center")
        guide.row_dimensions[offset].height = 26
    guide.column_dimensions["A"].width = 22
    guide.column_dimensions["B"].width = 100

    wb.save(output_path)
    return output_path


def export_match_scores_excel(match_id: int, output_path: str = None) -> str:
    """
    Exports actual saved match results to an .xlsx file using the exact 15-column format:
    Rank, Team Name, Team Kills,
    Player 1, Player 1 Kills, Player 1 Damage,
    Player 2, Player 2 Kills, Player 2 Damage,
    Player 3, Player 3 Kills, Player 3 Damage,
    Player 4, Player 4 Kills, Player 4 Damage.
    The exported file can be re-uploaded directly via the Excel import system.
    """
    from openpyxl.utils import get_column_letter

    os.makedirs(Config.EXCEL_EXPORT_DIR, exist_ok=True)
    if not output_path:
        output_path = os.path.join(Config.EXCEL_EXPORT_DIR, f"match_{match_id}_scores.xlsx")

    match = query_db("SELECT * FROM matches WHERE id = %s", (match_id,), one=True)
    tourney_id = match["tournament_id"] if match else None

    # Fetch match scores sorted by rank
    scores = query_db(
        """
        SELECT ms.*, t.team_name
        FROM match_scores ms
        JOIN teams t ON ms.team_id = t.id
        WHERE ms.match_id = %s
        ORDER BY ms.rank ASC, ms.total_points DESC
        """,
        (match_id,)
    ) or []

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Match Scores"
    headers = SCORE_TEMPLATE_HEADERS
    ws.append(headers)

    h_font, h_fill, h_align, h_border = get_header_style()
    ws.row_dimensions[1].height = 28
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"

    for col_num in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_num)
        cell.font = h_font
        cell.fill = h_fill
        cell.alignment = h_align
        cell.border = h_border

    body_center = Alignment(horizontal="center", vertical="center")
    body_left = Alignment(horizontal="left", vertical="center")

    row_idx = 2
    for score in scores:
        team_id = score["team_id"]
        # Fetch recorded player match scores for this team and match
        p_scores = query_db(
            """
            SELECT player_name, kills, damage
            FROM player_match_scores
            WHERE match_id = %s AND team_id = %s
            ORDER BY id ASC
            """,
            (match_id, team_id)
        ) or []

        # If fewer than 4 player scores recorded, look up registered team roster to fill names
        if len(p_scores) < 4:
            roster = query_db(
                "SELECT player_name FROM team_players WHERE team_id = %s ORDER BY id ASC",
                (team_id,)
            ) or []
            # Merge roster names if player match scores don't cover all slots
            while len(p_scores) < len(roster) and len(p_scores) < 4:
                idx = len(p_scores)
                p_scores.append({
                    "player_name": roster[idx]["player_name"],
                    "kills": None,
                    "damage": None
                })

        p1 = p_scores[0] if len(p_scores) > 0 else {}
        p2 = p_scores[1] if len(p_scores) > 1 else {}
        p3 = p_scores[2] if len(p_scores) > 2 else {}
        p4 = p_scores[3] if len(p_scores) > 3 else {}

        row_data = [
            score["rank"],
            score["team_name"],
            score["kills"],
            p1.get("player_name"),
            p1.get("kills"),
            p1.get("damage"),
            p2.get("player_name"),
            p2.get("kills"),
            p2.get("damage"),
            p3.get("player_name"),
            p3.get("kills"),
            p3.get("damage"),
            p4.get("player_name"),
            p4.get("kills"),
            p4.get("damage"),
        ]
        ws.append(row_data)

        ws.row_dimensions[row_idx].height = 22
        for col_num in range(1, len(headers) + 1):
            cell = ws.cell(row=row_idx, column=col_num)
            cell.border = h_border
            if col_num in (2, 4, 7, 10, 13):
                cell.alignment = body_left
            else:
                cell.alignment = body_center

        row_idx += 1

    widths = {
        "A": 10, "B": 24, "C": 14,
        "D": 18, "E": 15, "F": 16,
        "G": 18, "H": 15, "I": 16,
        "J": 18, "K": 15, "L": 16,
        "M": 18, "N": 15, "O": 16,
    }
    for col, width in widths.items():
        ws.column_dimensions[col].width = width

    wb.save(output_path)
    return output_path
