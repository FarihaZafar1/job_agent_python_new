"""
EMAIL NOTIFICATION AGENT
Sends approval-request emails to Fariha with Approve/Skip links
"""

import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText


def send_approval_email(job: dict):
    """Send a job alert email with approve/skip links."""
    backend_url = os.getenv("BACKEND_URL", "http://localhost:8000")
    approve_url = f"{backend_url}/api/jobs/{job['id']}/approve"
    skip_url = f"{backend_url}/api/jobs/{job['id']}/skip"

    html = f"""
    <html><body style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto;padding:20px;">
    <div style="background:#f0fdf4;border:1px solid #bbf7d0;border-radius:8px;padding:16px;">
      <h2 style="margin:0;color:#15803d;">{job['title']}</h2>
      <p>🏢 {job['company']}</p>
      <p>📍 {job['location']}</p>
      <p>💰 {job.get('salary', 'Not specified')}</p>
      <p>📊 CV Match: <strong>{job.get('match_score', 0)}%</strong></p>
    </div>
    <div style="text-align:center;margin:20px 0;">
      <a href="{approve_url}" style="background:#16a34a;color:#fff;padding:12px 28px;border-radius:8px;text-decoration:none;margin-right:10px;">✅ Apply Karo</a>
      <a href="{skip_url}" style="background:#dc2626;color:#fff;padding:12px 28px;border-radius:8px;text-decoration:none;">❌ Skip</a>
    </div>
    </body></html>
    """

    try:
        msg = MIMEMultipart("alternative")
        msg["From"] = os.getenv("EMAIL_FROM", os.getenv("EMAIL_USER"))
        msg["To"] = os.getenv("NOTIFY_EMAIL", os.getenv("EMAIL_USER"))
        msg["Subject"] = f"🔔 Job Alert: {job['title']} at {job['company']} ({job.get('match_score', 0)}% match)"
        msg.attach(MIMEText(html, "html"))

        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(os.getenv("EMAIL_USER"), os.getenv("EMAIL_PASS"))
            server.send_message(msg)

        return {"success": True}
    except Exception as e:
        print(f"Email notification error: {e}")
        return {"success": False, "error": str(e)}
