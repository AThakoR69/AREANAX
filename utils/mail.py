import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from config import Config
from utils.logger import app_logger, error_logger


def send_email(to_email: str, subject: str, html_content: str, text_content: str = None) -> bool:
    """
    Sends an HTML email using SMTP configuration.
    Gracefully logs and handles local environments where SMTP is unconfigured.
    """
    if not to_email:
        return False

    # Check if SMTP credentials are provided
    if not Config.MAIL_USERNAME or not Config.MAIL_PASSWORD:
        app_logger.info(
            f"[MOCK MAIL DISPATCH] To: {to_email} | Subject: {subject} | Content Preview: {text_content or html_content[:120]}"
        )
        return True

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = Config.MAIL_DEFAULT_SENDER
        msg["To"] = to_email

        if text_content:
            part1 = MIMEText(text_content, "plain", "utf-8")
            msg.attach(part1)

        part2 = MIMEText(html_content, "html", "utf-8")
        msg.attach(part2)

        with smtplib.SMTP(Config.MAIL_SERVER, Config.MAIL_PORT, timeout=10) as server:
            if Config.MAIL_USE_TLS:
                server.starttls()
            server.login(Config.MAIL_USERNAME, Config.MAIL_PASSWORD)
            server.sendmail(Config.MAIL_DEFAULT_SENDER, [to_email], msg.as_string())

        app_logger.info(f"Email sent successfully to {to_email}")
        return True
    except Exception as e:
        error_logger.error(f"Failed to send email to {to_email}: {e}")
        return False


def send_room_credentials_email(
    team_name: str,
    leader_name: str,
    leader_email: str,
    tournament_title: str,
    room_id: str,
    room_password: str,
    match_date: str,
    match_time: str
) -> bool:
    """
    Sends neon cyberpunk formatted Room ID & Password notice to team leader.
    """
    subject = f"⚡ [ArenaX MATCH ACCESS] Room ID & Password for {tournament_title}"
    
    html_body = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #0b0d17; color: #ffffff; padding: 20px; }}
            .container {{ max-width: 600px; margin: 0 auto; background: #121626; border: 1px solid #00f0ff; border-radius: 12px; padding: 30px; box-shadow: 0 0 20px rgba(0,240,255,0.2); }}
            .header {{ text-align: center; border-bottom: 1px solid #232946; padding-bottom: 20px; }}
            .title {{ font-size: 26px; font-weight: 800; color: #00f0ff; letter-spacing: 2px; margin: 0; }}
            .subtitle {{ color: #a855f7; font-size: 14px; margin-top: 5px; }}
            .badge {{ display: inline-block; background: #a855f7; color: #fff; padding: 4px 12px; border-radius: 4px; font-weight: bold; margin-top: 15px; }}
            .cred-box {{ background: #080a10; border: 1px dashed #a855f7; border-radius: 8px; padding: 20px; margin: 25px 0; text-align: center; }}
            .cred-title {{ color: #94a3b8; font-size: 13px; text-transform: uppercase; letter-spacing: 1px; margin-bottom: 5px; }}
            .cred-value {{ font-size: 24px; font-weight: bold; color: #00f0ff; letter-spacing: 3px; font-family: 'Courier New', Courier, monospace; }}
            .meta-table {{ width: 100%; margin-top: 20px; border-collapse: collapse; }}
            .meta-table td {{ padding: 8px 0; border-bottom: 1px solid #1e2438; font-size: 14px; }}
            .meta-label {{ color: #94a3b8; }}
            .meta-val {{ color: #f8fafc; font-weight: 600; text-align: right; }}
            .footer {{ text-align: center; margin-top: 30px; color: #64748b; font-size: 12px; border-top: 1px solid #232946; padding-top: 15px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1 class="title">ARENA<span style="color:#ff0055;">X</span></h1>
                <div class="subtitle">OFFICIAL MATCH ACCESS CREDENTIALS</div>
            </div>
            
            <p>Greetings Captain <strong>{leader_name}</strong> (Team: <strong>{team_name}</strong>),</p>
            <p>Your match room for <strong>{tournament_title}</strong> is now live. Please enter the custom room immediately with your registered squad.</p>
            
            <div class="cred-box">
                <div class="cred-title">ROOM ID</div>
                <div class="cred-value">{room_id}</div>
                <div style="height: 15px;"></div>
                <div class="cred-title">ROOM PASSWORD</div>
                <div class="cred-value">{room_password}</div>
            </div>
            
            <table class="meta-table">
                <tr>
                    <td class="meta-label">Tournament</td>
                    <td class="meta-val">{tournament_title}</td>
                </tr>
                <tr>
                    <td class="meta-label">Match Date</td>
                    <td class="meta-val">{match_date}</td>
                </tr>
                <tr>
                    <td class="meta-label">Match Time</td>
                    <td class="meta-val">{match_time}</td>
                </tr>
            </table>
            
            <p style="margin-top: 25px; color: #e2e8f0; font-size: 13px;">
                ⚠️ <em>Ensure all 4 squad members join the assigned team slot. Sharing credentials outside your registered roster is strictly prohibited.</em>
            </p>
            
            <div class="footer">
                ArenaX Esports Portal &copy; 2026. Compete. Conquer. Become Legend.
            </div>
        </div>
    </body>
    </html>
    """

    plain_text = f"""
    ArenaX Tournament Match Credentials
    Tournament: {tournament_title}
    Team: {team_name} (Captain: {leader_name})
    
    ROOM ID: {room_id}
    ROOM PASSWORD: {room_password}
    
    Date: {match_date} | Time: {match_time}
    Please join with your registered squad.
    """

    return send_email(leader_email, subject, html_body, plain_text)
