import os
import re
import cv2
import numpy as np
import pandas as pd
from PIL import Image
from config import Config
from utils.logger import app_logger, error_logger

# EasyOCR reader lazy instance
_ocr_reader = None


def get_ocr_reader():
    """Lazy loader for EasyOCR reader instance to optimize startup time."""
    global _ocr_reader
    if _ocr_reader is None:
        try:
            import easyocr
            # Initialize with English, CPU mode for broad compatibility
            _ocr_reader = easyocr.Reader(["en"], gpu=False)
            app_logger.info("EasyOCR Reader initialized successfully.")
        except Exception as e:
            error_logger.warning(f"EasyOCR initialization warning (using OpenCV regex fallback): {e}")
            _ocr_reader = None
    return _ocr_reader


def preprocess_image(image_path: str) -> np.ndarray:
    """
    Applies image enhancement (grayscale, safe aspect-preserving resize,
    CLAHE contrast boost, bilateral filter) for scoreboard text readability.
    """
    try:
        with open(image_path, "rb") as f:
            file_bytes = np.asarray(bytearray(f.read()), dtype=np.uint8)
        img = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
    except Exception:
        img = cv2.imread(image_path)

    if img is None:
        raise ValueError(f"Could not read image at path: {image_path}")

    # Scale large images down to max width 1920 for performance and memory
    h, w = img.shape[:2]
    if w > 1920 or h > 1080:
        scale = min(1920 / w, 1080 / h)
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    elif w < 600:
        scale = 2.0
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_CUBIC)

    # Convert to grayscale
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Enhance contrast using CLAHE
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)

    # Bilateral filter to reduce noise while preserving sharp scoreboard edges
    denoised = cv2.bilateralFilter(enhanced, 9, 75, 75)

    return denoised


def extract_scoreboard_data(image_path: str) -> dict:
    """
    Extracts team standings and kills from match scoreboard screenshot.
    Returns dict with team-level and player-level data:
    {
        'teams': [{'rank': 1, 'team_name': 'GodLike', 'kills': 12, 'confidence': 0.95}, ...],
        'players': [{'team_name': 'GodLike', 'player_name': 'Player1', 'kills': 3, 'confidence': 0.85}, ...]
    }
    """
    result = {
        'teams': [],
        'players': []
    }

    reader = get_ocr_reader()
    if reader is not None:
        try:
            processed_img = preprocess_image(image_path)
            raw_results = reader.readtext(processed_img)
            # raw_results: [ (bbox, text, prob), ... ]

            lines = []
            for item in raw_results:
                text = str(item[1]).strip()
                prob = float(item[2])
                if len(text) > 0:
                    lines.append({"text": text, "prob": prob, "box": item[0]})

            # Scoreboard line parsing heuristic
            result['teams'] = parse_ocr_lines(lines)
            # Try to extract player data if available
            result['players'] = parse_ocr_player_lines(lines)
        except Exception as e:
            error_logger.error(f"EasyOCR execution error: {e}")

    # If OCR didn't extract any teams, return empty with diagnostic warning — never fabricate data
    if not result['teams']:
        result['teams'] = []
        result['ocr_warning'] = "No scoreboard text could be automatically extracted from the screenshot. Please check image clarity or enter scores manually below."

    return result


def parse_ocr_lines(lines: list[dict]) -> list[dict]:
    """
    Heuristic parser to extract rank, team name, and kill counts from OCR line sequences.
    Supports BGMI, Free Fire, and CODM scoreboard text layouts.
    """
    rows = []
    seen_teams = set()

    for item in lines:
        text = item["text"].strip()
        if not text:
            continue

        # Look for rank + team + kill pattern (e.g. "#1 GodLike 12" or "1 Soul 8" or "1 GodLike Cyber Kills: 12")
        m = re.search(r"^(?:#|No\.|Rank)?\s*(\d+)\s+([A-Za-z0-9_\-\s]{2,25}?)\s+(?:(?:Kills|K|Pts|Elims)[:\s]*)?(\d{1,3})$", text, re.IGNORECASE)
        if m:
            r = int(m.group(1))
            t = m.group(2).strip()
            k = int(m.group(3))
            t_key = t.lower()
            if t_key not in seen_teams:
                seen_teams.add(t_key)
                rows.append({
                    "rank": r,
                    "team_name": t,
                    "kills": k,
                    "confidence": round(item["prob"], 2)
                })
            continue

        # Token based matching when first token is rank and last token is kill number
        tokens = text.split()
        if len(tokens) >= 3 and tokens[0].lstrip("#").isdigit() and tokens[-1].isdigit():
            r = int(tokens[0].lstrip("#"))
            t = " ".join(tokens[1:-1]).strip()
            # Clean common trailing labels like 'kills', 'pts'
            t = re.sub(r"\s+(?:kills|kill|pts|elims|pts)$", "", t, flags=re.IGNORECASE).strip()
            k = int(tokens[-1])
            t_key = t.lower()
            if t and len(t) >= 2 and t_key not in seen_teams:
                seen_teams.add(t_key)
                rows.append({
                    "rank": r,
                    "team_name": t,
                    "kills": k,
                    "confidence": round(item["prob"], 2)
                })

    # Sort by rank
    if rows:
        rows = sorted(rows, key=lambda x: x["rank"])
    return rows


def parse_ocr_player_lines(lines: list[dict]) -> list[dict]:
    """
    Heuristic parser to extract individual player statistics from OCR lines.
    Looks for patterns like "PlayerName: 5 kills" or similar.
    """
    players = []

    for item in lines:
        text = item["text"]
        # Match player name with kills pattern: "PlayerName 5" or "PlayerName: 5 kills"
        m = re.search(r"([A-Za-z0-9_\s]{2,15})\s*[:]\s*(\d{1,2})", text)
        if m:
            player_name = m.group(1).strip()
            kills = int(m.group(2))
            if player_name and len(player_name) > 2:
                players.append({
                    "player_name": player_name,
                    "kills": kills,
                    "confidence": round(item["prob"], 2)
                })
                continue

        # Alternative pattern: just name and number
        tokens = text.split()
        if len(tokens) == 2 and tokens[-1].isdigit():
            player_name = tokens[0]
            kills = int(tokens[1])
            if player_name and len(player_name) > 2:
                players.append({
                    "player_name": player_name,
                    "kills": kills,
                    "confidence": round(item["prob"], 2)
                })

    return players


def export_ocr_preview_to_excel(extracted_data: dict, output_filename: str = "match_result.xlsx") -> str:
    """
    Exports the verified or edited OCR scoreboard data into match_result.xlsx for standard import.
    Uses the exact 15-column format matching the ArenaX blank Excel template.
    """
    os.makedirs(Config.EXCEL_EXPORT_DIR, exist_ok=True)
    filepath = os.path.join(Config.EXCEL_EXPORT_DIR, output_filename)

    headers = [
        "Rank", "Team Name", "Team Kills",
        "Player 1", "Player 1 Kills", "Player 1 Damage",
        "Player 2", "Player 2 Kills", "Player 2 Damage",
        "Player 3", "Player 3 Kills", "Player 3 Damage",
        "Player 4", "Player 4 Kills", "Player 4 Damage",
    ]

    df_data = []
    teams = extracted_data.get('teams', [])
    for item in teams:
        row_dict = {
            "Rank": item.get("rank", None),
            "Team Name": item.get("team_name", ""),
            "Team Kills": item.get("kills", None),
        }
        for pnum in range(1, 5):
            row_dict[f"Player {pnum}"] = item.get(f"player{pnum}_name", item.get(f"p{pnum}_name", None))
            row_dict[f"Player {pnum} Kills"] = item.get(f"player{pnum}_kills", item.get(f"p{pnum}_kills", None))
            row_dict[f"Player {pnum} Damage"] = item.get(f"player{pnum}_damage", item.get(f"p{pnum}_damage", None))
        df_data.append(row_dict)

    df = pd.DataFrame(df_data, columns=headers)
    df.to_excel(filepath, index=False, engine="openpyxl")
    app_logger.info(f"Saved OCR preview export to {filepath}")
    return filepath
