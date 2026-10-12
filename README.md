# ArenaX — Esports Tournament Management Portal
> **Final Year MSCIT College Project**
> *Compete. Conquer. Become Legend.*

---

## 🎮 Overview

**ArenaX** is an automated, real-time Esports Tournament Management Portal built with **Python Flask**, **MariaDB 10.4.32 (XAMPP)**, **Bootstrap 5 (Cyberpunk/Neon Glassmorphism Theme)**, **Pandas & OpenPyXL** (Excel automation), and **EasyOCR & OpenCV** (Match screenshot scoreboard processing).

---

## ⚡ Key Features

1. **Cyberpunk / Neon / RGB Glassmorphism UI**: High-end gaming aesthetics, glowing buttons, live server clock, tournament countdowns, particle effects, dark/light theme switch.
2. **Squad & Player Registration**: Multi-player squad lineup registration with UID verification and duplicate detection.
3. **Automated Match Room Credentials**: Room ID & Password broadcasted automatically to team captains via email and player dashboard 15 minutes before match start.
4. **Official BGMI Point System**:
   - 1st Place: 15 Pts | 2nd: 12 Pts | 3rd: 10 Pts | 4th: 8 Pts | 5th: 6 Pts | 6th: 4 Pts | 7th: 2 Pts | 8th: 1 Pt | 9th+: 0 Pts
   - 1 Kill = 1 Point
5. **Live 5-Second AJAX Leaderboard**: Standings refresh asynchronously with podium badges.
6. **Excel Import & Export Engine**:
   - Export registered team rosters (`registered_teams.xlsx`)
   - Import match result spreadsheets (`Team Name, Rank, Kills`) with Pandas auto-calculation
   - Export standings to Excel & PDF.
7. **EasyOCR & OpenCV Scoreboard Extraction**: Upload in-game match result screenshots → extract rankings and kills → verify in editable preview table → instant import.
8. **Admin Operations Center**: Multi-tournament CRUD, match round scheduling, player management, audit logs, and analytics.

---

## 🛠️ Tech Stack & Requirements

| Layer | Technology |
|---|---|
| **Backend** | Python 3.13+ / Flask 3.0+ |
| **Database** | MariaDB 10.4.32 / MySQL (XAMPP Compatible) |
| **Frontend** | HTML5, CSS3, Bootstrap 5, Vanilla JS, AJAX Fetch API |
| **OCR** | EasyOCR + OpenCV Headless + Pillow |
| **Spreadsheets** | Pandas + OpenPyXL |
| **PDF Generation** | ReportLab |
| **Email Dispatch** | SMTP (`smtplib`) modular pipeline |

---

## 🚀 Quick Setup & Execution (Ready to Run)

### 1. Database Setup (XAMPP MariaDB)
1. Start **Apache** and **MySQL** in your **XAMPP Control Panel**.
2. Open **phpMyAdmin** (`http://localhost/phpmyadmin`) or MySQL CLI.
3. Import the `esports_db.sql` file:
   ```sql
   SOURCE d:/A ThakoR/PROJECT/esports_db.sql;
   ```

### 2. Python Environment & Dependencies
```powershell
# In the project directory
python -m pip install -r requirements.txt
```

### 3. Run the Application
```powershell
python app.py
```
Open your browser and navigate to: **`http://127.0.0.1:5000`**

---

## 🔐 Default Credentials

| Portal | Role | Username / Email | Password |
|---|---|---|---|
| **Admin Portal** (`/admin/login`) | Super Administrator | `admin@arenax.com` or `superadmin` | `admin123` |
| **Player Portal** (`/login`) | Demo Player / Captain | `player@arenax.com` | `player123` |
| **Player Portal** (`/login`) | Demo Player | `viper@arenax.com` | `player123` |

---

## 📁 Project Structure

```
ArenaX/
├── app.py                     # Flask application factory and main routes
├── config.py                  # Environment & database configuration
├── models.py                  # Data models and query abstractions
├── esports_db.sql             # Complete MariaDB schema and sample data
├── requirements.txt           # Python package dependencies
├── README.md                  # Project documentation
├── routes/                    # Modular Blueprints
│   ├── auth.py                # Player authentication
│   ├── user.py                # Player dashboard & notifications
│   ├── admin.py               # Admin operations & tournament CRUD
│   ├── tournament.py          # Public tournaments & squad registration
│   ├── leaderboard.py         # Live standings & PDF export
│   ├── excel.py               # Excel imports/exports
│   ├── ocr.py                 # EasyOCR screenshot scoreboard processing
│   ├── profile.py             # Player profile & settings
│   └── api.py                 # Live server clock & AJAX endpoints
├── utils/                     # Core Business Logic & Helpers
│   ├── db.py                  # MariaDB connection pooling
│   ├── points.py              # BGMI point calculation engine
│   ├── mail.py                # Room ID email dispatch
│   ├── validation.py          # Input & UID validation
│   ├── helper.py              # Auth decorators & activity logger
│   ├── excel_export.py        # OpenPyXL export engine
│   ├── excel_import.py        # Pandas match score parser
│   ├── ocr_engine.py          # EasyOCR + OpenCV pipeline
│   └── pdf_export.py          # ReportLab PDF report generator
├── templates/                 # Cyberpunk Glassmorphism UI
│   ├── layout/                # base.html, navbar.html, sidebar.html, footer.html, loader.html
│   ├── home.html, login.html, register.html, dashboard.html, tournament.html, etc.
│   └── admin/                 # admin_login.html, dashboard.html, tournaments.html, upload_ocr.html, etc.
├── static/                    # CSS, JS, Fonts & Uploads
│   ├── css/                   # style.css, glass.css, animation.css, leaderboard.css, admin.css, responsive.css
│   ├── js/                    # main.js, leaderboard.js, countdown.js, ajax.js, search.js, filter.js, admin.js
│   ├── uploads/               # profile/, teams/, tournaments/, ocr/, temp/
│   └── excel/                 # imports/, exports/
└── tests/                     # Automated Test Suite (pytest)
```

---

## 🧪 Running Tests

```powershell
pytest tests/
```
