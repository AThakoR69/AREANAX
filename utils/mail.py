import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from config import Config
from utils.logger import app_logger, error_logger


def send_email(to_email: str, subject: str, html_content: str, text_content: str = None, log_body: bool = True) -> bool:
    """
    Sends an HTML email using SMTP configuration.
    Gracefully logs and handles local environments where SMTP is unconfigured.
    """
    if not to_email:
        return False

    # Check if SMTP credentials are provided
    if not Config.MAIL_USERNAME or not Config.MAIL_PASSWORD:
        if log_body:
            preview = (text_content or html_content or "")[:120]
            app_logger.warning(f"[SMTP NOT CONFIGURED] To: {to_email} | Subject: {subject} | Preview: {preview} | Configure MAIL_USERNAME and MAIL_PASSWORD in .env")
        else:
            app_logger.warning(f"[SMTP NOT CONFIGURED] To: {to_email} | Subject: {subject} | Configure MAIL_USERNAME and MAIL_PASSWORD in .env")
        return False

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        # Gmail requires From to match the authenticated account
        sender_email = Config.MAIL_USERNAME if ("@" in Config.MAIL_USERNAME) else Config.MAIL_DEFAULT_SENDER
        msg["From"] = f"ArenaX <{sender_email}>"
        msg["To"] = to_email

        if text_content:
            part1 = MIMEText(text_content, "plain", "utf-8")
            msg.attach(part1)

        part2 = MIMEText(html_content, "html", "utf-8")
        msg.attach(part2)

        # Handle Gmail app password whitespace if present
        mail_password = Config.MAIL_PASSWORD.strip() if Config.MAIL_PASSWORD else ""

        with smtplib.SMTP(Config.MAIL_SERVER, Config.MAIL_PORT, timeout=30) as server:
            server.ehlo()
            if Config.MAIL_USE_TLS:
                server.starttls()
                server.ehlo()
            server.login(Config.MAIL_USERNAME, mail_password)
            server.sendmail(sender_email, [to_email], msg.as_string())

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
    match_time: str,
    game_name: str = ""
) -> bool:
    """
    Sends premium esports dark-mode styled Room ID & Password notice to team leader.
    Uses solid inline styles and high-contrast pure white text to ensure maximum readability in Gmail and all email clients.
    """
    game_label = f"[{game_name}] " if game_name else ""
    subject = f"⚡ {game_label}[ArenaX MATCH ACCESS] Room ID & Password for {tournament_title}"
    
    game_row = f"""
                <tr>
                    <td style="padding: 10px 8px; border-bottom: 1px solid #232946; color: #94a3b8; font-size: 14px;">Game Title</td>
                    <td style="padding: 10px 8px; border-bottom: 1px solid #232946; color: #ffffff; font-weight: 700; text-align: right; font-size: 14px;">{game_name}</td>
                </tr>
    """ if game_name else ""

    html_body = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Match Access Credentials</title>
    </head>
    <body style="margin: 0; padding: 20px 10px; background-color: #0b0d17; font-family: 'Segoe UI', Arial, sans-serif; -webkit-font-smoothing: antialiased;">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color: #0b0d17;">
            <tr>
                <td align="center">
                    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="max-width: 600px; background-color: #121626; border: 1px solid #00f0ff; border-radius: 12px; padding: 25px; box-shadow: 0 0 25px rgba(0,240,255,0.25);">
                        <!-- Header -->
                        <tr>
                            <td align="center" style="border-bottom: 2px solid #232946; padding-bottom: 20px;">
                                <h1 style="margin: 0; font-size: 28px; font-weight: 900; color: #00f0ff; letter-spacing: 3px; font-family: 'Segoe UI', Arial, sans-serif;">
                                    ARENA<span style="color: #ff0055;">X</span>
                                </h1>
                                <div style="color: #a855f7; font-size: 13px; font-weight: 700; letter-spacing: 2px; text-transform: uppercase; margin-top: 6px;">
                                    OFFICIAL MATCH ACCESS CREDENTIALS
                                </div>
                            </td>
                        </tr>
                        
                        <!-- Salutation & Body Text (High Contrast Pure White) -->
                        <tr>
                            <td style="padding-top: 25px;">
                                <p style="margin: 0 0 16px 0; color: #ffffff !important; font-size: 16px; line-height: 1.6; font-weight: 400;">
                                    Greetings Captain <strong style="color: #00f0ff !important; font-weight: 700;">{leader_name}</strong> (Team: <strong style="color: #ffffff !important; font-weight: 700;">{team_name}</strong>),
                                </p>
                                <p style="margin: 0 0 20px 0; color: #ffffff !important; font-size: 15px; line-height: 1.6;">
                                    Your match room for <strong style="color: #ffd700 !important; font-weight: 700;">{tournament_title}</strong> is now live. Please enter the custom room immediately with your registered squad.
                                </p>
                            </td>
                        </tr>
                        
                        <!-- Credentials Box -->
                        <tr>
                            <td>
                                <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color: #080a10; border: 2px dashed #00f0ff; border-radius: 10px; margin: 15px 0 25px 0;">
                                    <tr>
                                        <td align="center" style="padding: 20px 15px;">
                                            <div style="color: #94a3b8; font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 2px; margin-bottom: 6px;">
                                                ROOM ID
                                            </div>
                                            <div style="color: #00f0ff; font-size: 32px; font-weight: 900; letter-spacing: 4px; font-family: 'Courier New', Courier, monospace; line-height: 1.2;">
                                                {room_id}
                                            </div>
                                            
                                            <div style="height: 18px; line-height: 18px;">&nbsp;</div>
                                            
                                            <div style="color: #94a3b8; font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 2px; margin-bottom: 6px;">
                                                ROOM PASSWORD
                                            </div>
                                            <div style="color: #ff0055; font-size: 30px; font-weight: 900; letter-spacing: 4px; font-family: 'Courier New', Courier, monospace; line-height: 1.2;">
                                                {room_password}
                                            </div>
                                        </td>
                                    </tr>
                                </table>
                            </td>
                        </tr>
                        
                        <!-- Match Meta Table -->
                        <tr>
                            <td>
                                <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="border-collapse: collapse; margin-top: 10px;">
                                    {game_row}
                                    <tr>
                                        <td style="padding: 10px 8px; border-bottom: 1px solid #232946; color: #94a3b8; font-size: 14px;">Tournament</td>
                                        <td style="padding: 10px 8px; border-bottom: 1px solid #232946; color: #ffffff; font-weight: 700; text-align: right; font-size: 14px;">{tournament_title}</td>
                                    </tr>
                                    <tr>
                                        <td style="padding: 10px 8px; border-bottom: 1px solid #232946; color: #94a3b8; font-size: 14px;">Match Date</td>
                                        <td style="padding: 10px 8px; border-bottom: 1px solid #232946; color: #ffffff; font-weight: 700; text-align: right; font-size: 14px;">{match_date}</td>
                                    </tr>
                                    <tr>
                                        <td style="padding: 10px 8px; border-bottom: 1px solid #232946; color: #94a3b8; font-size: 14px;">Match Time</td>
                                        <td style="padding: 10px 8px; border-bottom: 1px solid #232946; color: #00f0ff; font-weight: 700; text-align: right; font-size: 14px;">{match_time}</td>
                                    </tr>
                                </table>
                            </td>
                        </tr>
                        
                        <!-- Advisory / Warning -->
                        <tr>
                            <td style="padding-top: 25px;">
                                <div style="background-color: rgba(239, 68, 68, 0.15); border-left: 4px solid #ef4444; border-radius: 4px; padding: 12px 16px;">
                                    <p style="margin: 0; color: #ffffff !important; font-size: 13px; line-height: 1.5;">
                                        ⚠️ <strong style="color: #ef4444;">Squad Notice:</strong> Ensure all squad members join the assigned team slot. Sharing room credentials with players outside your roster is strictly prohibited and subject to immediate team disqualification.
                                    </p>
                                </div>
                            </td>
                        </tr>
                        
                        <!-- Footer -->
                        <tr>
                            <td align="center" style="border-top: 1px solid #232946; margin-top: 30px; padding-top: 20px; color: #64748b; font-size: 12px;">
                                <p style="margin: 0; color: #94a3b8;">ArenaX Esports Portal &copy; 2026. All rights reserved.</p>
                                <p style="margin: 4px 0 0 0; color: #00f0ff; font-weight: 600;">Compete. Conquer. Become Legend.</p>
                            </td>
                        </tr>
                    </table>
                </td>
            </tr>
        </table>
    </body>
    </html>
    """

    plain_text = f"""
    ArenaX Tournament Match Credentials
    {f"Game: {game_name}" if game_name else ""}
    Tournament: {tournament_title}
    Team: {team_name} (Captain: {leader_name})
    
    ROOM ID: {room_id}
    ROOM PASSWORD: {room_password}
    
    Date: {match_date} | Time: {match_time}
    Please join with your registered squad immediately.
    """

    return send_email(leader_email, subject, html_body, plain_text)


def send_otp_email(to_email: str, recipient_name: str, otp_code: str, expiry_minutes: int = 5) -> bool:
    """
    Sends secure email verification OTP to newly registered user.
    Uses solid inline styles and pure white text for 100% email client compatibility.
    """
    subject = f"⚡ [ArenaX] {otp_code} is your Email Verification Code"

    html_body = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Email Verification</title>
    </head>
    <body style="margin: 0; padding: 20px 10px; background-color: #0b0d17; font-family: 'Segoe UI', Arial, sans-serif; -webkit-font-smoothing: antialiased;">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color: #0b0d17;">
            <tr>
                <td align="center">
                    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="max-width: 540px; background-color: #121626; border: 1px solid #00f0ff; border-radius: 12px; padding: 25px; box-shadow: 0 0 25px rgba(0,240,255,0.25);">
                        <!-- Header -->
                        <tr>
                            <td align="center" style="border-bottom: 2px solid #232946; padding-bottom: 20px;">
                                <h1 style="margin: 0; font-size: 28px; font-weight: 900; color: #00f0ff; letter-spacing: 3px; font-family: 'Segoe UI', Arial, sans-serif;">
                                    ARENA<span style="color: #ff0055;">X</span>
                                </h1>
                                <div style="color: #a855f7; font-size: 13px; font-weight: 700; letter-spacing: 2px; text-transform: uppercase; margin-top: 6px;">
                                    PLAYER ACCOUNT VERIFICATION
                                </div>
                            </td>
                        </tr>
                        
                        <!-- Salutation & Body Text -->
                        <tr>
                            <td style="padding-top: 25px;">
                                <p style="margin: 0 0 16px 0; color: #ffffff !important; font-size: 16px; line-height: 1.6;">
                                    Greetings <strong style="color: #00f0ff !important;">{recipient_name}</strong>,
                                </p>
                                <p style="margin: 0 0 20px 0; color: #ffffff !important; font-size: 14px; line-height: 1.6;">
                                    Thank you for joining <strong>ArenaX</strong>. Use the 6-digit one-time verification passcode below to verify your email address and activate your player profile.
                                </p>
                            </td>
                        </tr>
                        
                        <!-- OTP Code Box -->
                        <tr>
                            <td>
                                <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color: #080a10; border: 2px dashed #00f0ff; border-radius: 10px; margin: 10px 0 20px 0;">
                                    <tr>
                                        <td align="center" style="padding: 22px 15px;">
                                            <div style="color: #94a3b8; font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 2px; margin-bottom: 8px;">
                                                VERIFICATION PASSCODE
                                            </div>
                                            <div style="color: #00f0ff; font-size: 40px; font-weight: 900; letter-spacing: 8px; font-family: 'Courier New', Courier, monospace; line-height: 1.2;">
                                                {otp_code}
                                            </div>
                                            <div style="color: #f59e0b; font-size: 13px; font-weight: 700; margin-top: 10px;">
                                                ⏱️ Valid for {expiry_minutes} minutes
                                            </div>
                                        </td>
                                    </tr>
                                </table>
                            </td>
                        </tr>
                        
                        <!-- Security Warning -->
                        <tr>
                            <td>
                                <div style="background-color: rgba(239, 68, 68, 0.15); border-left: 4px solid #ef4444; border-radius: 4px; padding: 12px 16px;">
                                    <p style="margin: 0; color: #ffffff !important; font-size: 13px; line-height: 1.5;">
                                        🔒 <strong style="color: #ef4444;">Security Notice:</strong> Never share this OTP with anyone. ArenaX administrators will never ask for your verification code or password.
                                    </p>
                                </div>
                            </td>
                        </tr>
                        
                        <!-- Footer -->
                        <tr>
                            <td align="center" style="border-top: 1px solid #232946; margin-top: 30px; padding-top: 20px; color: #64748b; font-size: 12px;">
                                <p style="margin: 0; color: #94a3b8;">ArenaX Esports Portal &copy; 2026. All rights reserved.</p>
                                <p style="margin: 4px 0 0 0; color: #00f0ff; font-weight: 600;">Compete. Conquer. Become Legend.</p>
                            </td>
                        </tr>
                    </table>
                </td>
            </tr>
        </table>
    </body>
    </html>
    """

    plain_text = f"""
    ArenaX Email Verification
    Hello {recipient_name},
    
    Your 6-digit verification code is: {otp_code}
    This code is valid for {expiry_minutes} minutes.
    
    Never share this OTP with anyone.
    ArenaX Esports Portal 2026.
    """

    return send_email(to_email, subject, html_body, plain_text, log_body=False)

    return send_email(to_email, subject, html_body, plain_text, log_body=False)
