import os
import requests

def send_interview_link(recipient_email: str, session_id: str, role_name: str, frontend_url: str = None):
    if not frontend_url:
        frontend_url = os.getenv("FRONTEND_URL", "https://hirepilot-backend-jlaw.onrender.com")
        
    resend_api_key = os.getenv("RESEND_API_KEY")
    if not resend_api_key:
        print("RESEND_API_KEY not set. Skipping email send.")
        return
        
    link = f"{frontend_url}/candidate.html?token={session_id}"
    
    html_content = f"""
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
    
    headers = {
        "Authorization": f"Bearer {resend_api_key}",
        "Content-Type": "application/json"
    }
    
    payload = {
        # Resend requires you to use this exact 'from' address on the free tier unless you verify a custom domain
        "from": "HirePilot AI <onboarding@resend.dev>",
        "to": [recipient_email],
        "subject": f"Invitation to Interview for {role_name} - HirePilot AI",
        "html": html_content
    }
    
    try:
        response = requests.post("https://api.resend.com/emails", json=payload, headers=headers)
        if response.status_code in [200, 201]:
            print(f"Email sent successfully to {recipient_email}")
        else:
            print(f"Failed to send email to {recipient_email}: {response.text}")
    except Exception as e:
        print(f"Error sending email via Resend: {e}")
