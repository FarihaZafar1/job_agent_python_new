"""
GOOGLE FALLBACK AGENT
When LinkedIn hits a login wall:
1. Guess company website from name (company.com/careers, /jobs, /contact)
2. Extract email from those pages
3. Fallback to search if needed
"""

import re
from playwright.async_api import async_playwright
from app.nlp.engine import extract_email

PREFERRED_DOMAINS = [
    "rozee.pk", "indeed.com", "glassdoor.com", "bayt.com",
    "mustakbil.com", "careers.", "jobs.", "talent.",
    "greenhouse.io", "lever.co", "workable.com", "bamboohr.com",
    "smartrecruiters.com", "breezy.hr"
]

BLOCKED_DOMAINS = ["linkedin.com", "facebook.com"]


async def extract_email_from_page(url: str) -> str | None:
    """Open a webpage and extract any apply/contact email from it."""
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
            )
            page = await context.new_page()
            await page.goto(url, wait_until="domcontentloaded", timeout=20000)
            await page.wait_for_timeout(1500)
            page_text = await page.evaluate("() => document.body.innerText")
            await browser.close()

        email = extract_email(page_text)
        if email:
            print(f"   ✅ Email found: {email}")
            return email

    except Exception as e:
        pass  # silently skip failed pages

    return None


async def search_google_for_job(job_title: str, company: str) -> dict:
    """Fallback: search DuckDuckGo for company career page."""
    query = f"{company} careers jobs apply email Pakistan"
    result = {"found": False, "url": None, "source": None, "alternatives": []}

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
            )
            page = await context.new_page()
            search_url = f"https://html.duckduckgo.com/html/?q={query}"
            await page.goto(search_url, wait_until="domcontentloaded", timeout=20000)
            await page.wait_for_timeout(1500)

            links = await page.eval_on_selector_all(
                "a[href^='http']",
                "elements => elements.map(e => e.href)"
            )
            await browser.close()

        candidate_links = [
            l for l in links
            if "duckduckgo.com" not in l
            and not any(bd in l.lower() for bd in BLOCKED_DOMAINS)
        ]
        candidate_links = list(dict.fromkeys(candidate_links))

        company_slug = company.lower().replace(" ", "").replace(".", "")[:8]
        for link in candidate_links:
            if company_slug in link.lower().replace("-", "").replace(".", ""):
                result["found"] = True
                result["url"] = link
                result["source"] = "company_career_page"
                break

        if not result["found"]:
            for link in candidate_links:
                if any(pd in link.lower() for pd in PREFERRED_DOMAINS):
                    result["found"] = True
                    result["url"] = link
                    result["source"] = "job_board"
                    break

        result["alternatives"] = candidate_links[:5]

    except Exception as e:
        print(f"Search error: {e}")

    return result


async def find_alternative_apply_url(job_title: str, company: str, blocked_url: str) -> dict:
    """
    Main entry point:
    1. Guess company website → try /careers, /jobs, /contact
    2. Extract email from those pages
    3. Fallback to search
    """
    print(f"🔍 LinkedIn login wall detected for '{job_title}' @ {company} — finding email...")

    result = {"found": False, "url": None, "email_found": None}

    # Step 1: Guess company website slug
    slug = company.lower().strip()
    for ch in [" ", ",", ".", "(", ")", "&", "/", "\\", "'"]:
        slug = slug.replace(ch, "")
    # Remove common suffixes
    for suffix in ["technologies", "solutions", "systems", "pvtltd", "ltd", "inc", "llc", "pk"]:
        if slug.endswith(suffix) and len(slug) > len(suffix) + 3:
            slug = slug[:-len(suffix)]

    base_urls = [
        f"https://www.{slug}.com",
        f"https://{slug}.com",
        f"https://{slug}.pk",
        f"https://www.{slug}.pk",
    ]

    career_paths = ["/careers", "/jobs", "/contact", "/about", "/join-us",
                    "/work-with-us", "/hiring", "/apply"]

    for base in base_urls:
        for path in career_paths:
            url = base + path
            print(f"   Trying: {url}")
            email = await extract_email_from_page(url)
            if email:
                print(f"📧 Email found at {url}: {email}")
                result["found"]       = True
                result["url"]         = url
                result["email_found"] = email
                return result

    # Step 2: Fallback to search
    print(f"   No direct email — trying search...")
    search_result = await search_google_for_job(job_title, company)
    if search_result.get("found"):
        career_url = search_result["url"]
        email = await extract_email_from_page(career_url)
        if email:
            search_result["email_found"] = email
            print(f"📧 Email found via search: {email}")
        return search_result

    print(f"⚠️ No email found for '{company}'")
    return result