import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os

SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587

def send_interview_link(recipient_email: str, session_id: str, role_name: str, frontend_url: str = None):
    if not frontend_url:
        frontend_url = os.getenv("FRONTEND_URL", "https://hirepilot-backend-jlaw.onrender.com")
    sender_email = os.getenv("SMTP_EMAIL")
    sender_password = os.getenv("SMTP_PASSWORD")
    
    if not sender_email or not sender_password:
        print("SMTP_EMAIL or SMTP_PASSWORD not set. Skipping email send.")
        return
        
    link = f"{frontend_url}/candidate.html?token={session_id}"
    
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"Invitation to Interview for {role_name} - HirePilot AI"
    msg["From"] = f"HirePilot AI <{sender_email}>"
    msg["To"] = recipient_email
    
    text = f"You have been invited to an AI interview for the {role_name} position.\nPlease click the link below to start:\n{link}\n\nNote: This link is unique to you and will expire in 24 hours."
    
    html = f"""
    <html>
      <body style="font-family: Arial, sans-serif; color: #333; line-height: 1.6;">
        <h2 style="color: #2c3e50;">HirePilot AI Interview Invitation</h2>
        <p>You have been invited to complete a preliminary AI interview for the <strong>{role_name}</strong> position.</p>
        <p>Your unique interview link is below. Please note that this link is tied exclusively to your email address and will expire in 24 hours.</p>
        <div style="margin: 25px 0;">
            <a href="{link}" style="background-color: #00ff88; color: #0b0f19; padding: 12px 24px; text-decoration: none; font-weight: bold; border-radius: 6px; font-size: 16px;">Start Interview</a>
        </div>
        <p>Or copy and paste this link into your browser:</p>
        <p><a href="{link}" style="color: #3498db;">{link}</a></p>
        <br/>
        <p>Good luck!</p>
      </body>
    </html>
    """
    
    msg.attach(MIMEText(text, "plain"))
    msg.attach(MIMEText(html, "html"))
    
    try:
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, recipient_email, msg.as_string())
        server.quit()
        print(f"Email sent successfully to {recipient_email}")
    except Exception as e:
        print(f"Failed to send email to {recipient_email}: {e}")
