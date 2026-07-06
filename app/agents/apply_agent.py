"""
APPLY AGENT
Handles both:
1. Email applications (SMTP via Gmail)
2. Portal applications (Playwright browser automation)
"""

import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from playwright.async_api import async_playwright
from groq import Groq
import json

groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

CV_PATH = "assets/Fariha_Zafar_CV.pdf"


def send_email(to_email: str, subject: str, body: str) -> dict:
    """Send application email via Gmail SMTP with CV attached."""
    try:
        msg = MIMEMultipart()
        msg["From"] = os.getenv("EMAIL_FROM", os.getenv("EMAIL_USER"))
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))

        if os.path.exists(CV_PATH):
            with open(CV_PATH, "rb") as f:
                attachment = MIMEApplication(f.read(), _subtype="pdf")
                attachment.add_header("Content-Disposition", "attachment", filename="Fariha_Zafar_CV.pdf")
                msg.attach(attachment)

        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(os.getenv("EMAIL_USER"), os.getenv("EMAIL_PASS"))
            server.send_message(msg)

        return {"success": True, "method": "email", "sent_to": to_email}
    except Exception as e:
        return {"success": False, "error": str(e)}


async def decide_form_action(page, job_title: str, company: str, stage: str) -> dict:
    """Ask Groq (vision not available on free tier) to analyze page text and decide next action."""
    page_text = await page.evaluate("() => document.body.innerText.slice(0, 2000)")

    prompt = f"""You're controlling a browser applying to: "{job_title}" at {company}. Stage: {stage}

PAGE TEXT: {page_text[:1500]}

Respond in EXACT JSON only:
For initial_load: {{"action": "click_apply", "button_text": "text to search for"}} OR {{"action": "form_visible"}} OR {{"action": "needs_email", "email": "found email if any"}}
For form_page: {{"action": "fill_form"}} OR {{"action": "login_required"}}
For pre_submit: {{"action": "submit"}}"""

    try:
        response = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=200
        )
        text = response.choices[0].message.content.strip()
        text = text.replace("```json", "").replace("```", "").strip()
        return json.loads(text)
    except Exception:
        return {"action": "unknown"}


async def fill_common_fields(page, job_title: str, company: str, custom_cv: dict):
    """Fill commonly-named application form fields."""
    from app.nlp.cv_profile import FARIHA_PROFILE

    field_map = {
        'input[name*="name" i], input[placeholder*="name" i]': FARIHA_PROFILE["name"],
        'input[type="email"], input[name*="email" i]': FARIHA_PROFILE["email"],
        'input[type="tel"], input[name*="phone" i]': FARIHA_PROFILE["phone"],
        'input[name*="linkedin" i]': f"https://{FARIHA_PROFILE['linkedin']}",
        'textarea[name*="cover" i], textarea[placeholder*="message" i]':
            custom_cv.get("cover_note", f"I am applying for {job_title} at {company}."),
        'input[name*="location" i], input[name*="city" i]': "Lahore, Pakistan"
    }

    for selector, value in field_map.items():
        try:
            el = await page.query_selector(selector)
            if el:
                await el.click(click_count=3)
                await el.type(value, delay=30)
        except Exception:
            pass

    # Upload CV
    if os.path.exists(CV_PATH):
        try:
            file_input = await page.query_selector('input[type="file"]')
            if file_input:
                await file_input.set_input_files(CV_PATH)
        except Exception:
            pass


async def apply_via_portal(job_url: str, job_title: str, company: str, apply_email: str, custom_cv: dict, _retry: bool = False) -> dict:
    """Apply via company website using Playwright automation.
    If the URL is LinkedIn (login-walled) or hits a login wall, automatically
    searches Google for an alternative direct-apply URL (company career page
    or another job board) and retries on that instead.
    """
    steps = []

    # ── LinkedIn always requires login for apply — try email extraction first, then Google fallback ──
    if "linkedin.com" in job_url.lower() and not _retry:
        steps.append("LinkedIn URL detected")

        # Step 1: Try to extract company email directly from the LinkedIn job page
        # (sometimes visible in description before login wall, or "apply via email" jobs)
        extracted_email = None
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                context = await browser.new_context(
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
                )
                page = await context.new_page()
                await page.goto(job_url, wait_until="domcontentloaded", timeout=20000)
                await page.wait_for_timeout(1500)
                page_text = await page.evaluate("() => document.body.innerText")
                await browser.close()

            from app.nlp.engine import extract_email
            extracted_email = extract_email(page_text)
        except Exception as e:
            steps.append(f"LinkedIn email extraction failed: {e}")

        final_email = extracted_email or apply_email
        if final_email:
            steps.append(f"Found email ({'on LinkedIn page' if extracted_email else 'from job listing'}): {final_email}")
            result = generate_email_and_send(job_title, company, final_email, custom_cv)
            result["steps"] = steps
            return result

        # Step 2: No email found — search Google for direct apply link (company career page / other job board)
        from app.agents.google_fallback import find_alternative_apply_url
        steps.append("No email found — searching Google for direct apply link")

        fallback = await find_alternative_apply_url(job_title, company, job_url)

        # Email found on company career page — send ATS-optimized application email
        if fallback.get("email_found"):
            email = fallback["email_found"]
            steps.append(f"Email found via company website: {email}")
            result = generate_email_and_send(job_title, company, email, custom_cv)
            result["steps"] = steps
            return result

        # No email but found career page — try portal apply
        if fallback.get("found"):
            steps.append(f"Found career page: {fallback['url']} — trying portal apply")
            result = await apply_via_portal(fallback["url"], job_title, company, apply_email, custom_cv, _retry=True)
            result["steps"] = steps + result.get("steps", [])
            return result
        else:
            steps.append("No alternative found on Google either")
            return {
                "success": False,
                "steps": steps,
                "reason": "LinkedIn login-walled, no email found, no Google alternative found",
                "manual_apply_url": job_url
            }

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
            )
            page = await context.new_page()

            await page.goto(job_url, wait_until="domcontentloaded", timeout=45000)
            await page.wait_for_timeout(2000)
            steps.append("Navigated to job page")

            decision = await decide_form_action(page, job_title, company, "initial_load")

            if decision.get("action") == "click_apply":
                button_text = decision.get("button_text", "Apply")
                try:
                    apply_btn = page.get_by_text(button_text, exact=False).first
                    await apply_btn.click(timeout=5000)
                    steps.append(f"Clicked apply button: {button_text}")
                    await page.wait_for_timeout(2000)
                except Exception:
                    steps.append("Could not find apply button — trying common selectors")
                    for sel in ['button:has-text("Apply")', 'a:has-text("Apply")', '.apply-btn']:
                        try:
                            await page.click(sel, timeout=3000)
                            steps.append(f"Clicked via selector: {sel}")
                            break
                        except Exception:
                            continue

            elif decision.get("action") == "needs_email":
                email_found = decision.get("email") or apply_email
                if email_found:
                    await browser.close()
                    emails = generate_email_and_send(job_title, company, email_found, custom_cv)
                    return emails

            form_decision = await decide_form_action(page, job_title, company, "form_page")

            if form_decision.get("action") == "login_required":
                steps.append("Login required on this site too")
                await browser.close()

                # If this was already a Google fallback retry, don't loop — try email or give up
                if _retry:
                    if apply_email:
                        result = generate_email_and_send(job_title, company, apply_email, custom_cv)
                        result["steps"] = steps
                        return result
                    return {"success": False, "steps": steps, "reason": "Login required, no email fallback", "manual_apply_url": job_url}

                # Otherwise try Google fallback from here too
                from app.agents.google_fallback import find_alternative_apply_url
                fallback = await find_alternative_apply_url(job_title, company, job_url)
                if fallback.get("found"):
                    result = await apply_via_portal(fallback["url"], job_title, company, apply_email, custom_cv, _retry=True)
                    result["steps"] = steps + result.get("steps", [])
                    return result

                if apply_email:
                    result = generate_email_and_send(job_title, company, apply_email, custom_cv)
                    result["steps"] = steps
                    return result
                return {"success": False, "steps": steps, "reason": "Login required, no fallback available", "manual_apply_url": job_url}

            await fill_common_fields(page, job_title, company, custom_cv)
            steps.append("Filled application form")

            submit_decision = await decide_form_action(page, job_title, company, "pre_submit")
            if submit_decision.get("action") == "submit":
                try:
                    await page.click('button[type="submit"], input[type="submit"]', timeout=5000)
                    await page.wait_for_timeout(3000)
                    steps.append("Form submitted")
                except Exception as e:
                    steps.append(f"Submit click failed: {e}")

            confirm_text = await page.evaluate("() => document.body.innerText.slice(0, 1000)")
            success = any(w in confirm_text.lower() for w in ["thank", "success", "submitted", "received"])

            await browser.close()

            return {"success": success, "method": "portal", "steps": steps}

    except Exception as e:
        steps.append(f"Error: {str(e)}")
        if apply_email:
            return generate_email_and_send(job_title, company, apply_email, custom_cv)
        return {"success": False, "steps": steps, "error": str(e)}


def generate_email_and_send(job_title: str, company: str, apply_email: str, custom_cv: dict) -> dict:
    """Generate email content and send it."""
    from app.agents.cv_agent import generate_application_email

    email_data = generate_application_email(job_title, company, apply_email, custom_cv)
    result = send_email(apply_email, email_data["subject"], email_data["body"])
    result["subject"] = email_data["subject"]
    result["body"] = email_data["body"]
    return result