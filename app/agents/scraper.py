"""
SCRAPER AGENT
Uses Playwright to scrape Rozee.pk, Indeed Pakistan, LinkedIn
Strict Pakistan-only location filter
"""

from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
import asyncio
import re

FOREIGN_KEYWORDS = [
    "uk", "united kingdom", "england", "london", "manchester", "birmingham",
    "midlands", "yorkshire", "scotland", "wales", "ireland",
    "usa", "united states", "canada", "australia", "india", "dubai", "uae",
    "germany", "europe", "singapore", "malaysia"
]

PAKISTAN_KEYWORDS = ["lahore", "islamabad", "karachi", "rawalpindi", "faisalabad", "pakistan", "remote"]


def is_pakistan_job(location: str, description: str = "") -> bool:
    """Strict filter — reject any job not clearly in Pakistan."""
    loc_lower = (location or "").lower()
    desc_lower = (description or "").lower()

    for kw in FOREIGN_KEYWORDS:
        if kw in loc_lower:
            return False

    for kw in PAKISTAN_KEYWORDS:
        if kw in loc_lower:
            return True

    if not location or location.strip() == "":
        for kw in PAKISTAN_KEYWORDS:
            if kw in desc_lower:
                return True
        return False

    return False


async def scrape_rozee(page, keyword: str, location: str) -> list:
    jobs = []
    try:
        search_query = f"{keyword} Pakistan"
        loc_param = "" if location == "Remote" else location
        url = f"https://www.rozee.pk/job/jsearch/q/{search_query}/fc/1"
        if loc_param:
            url += f"/l/{loc_param}"

        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_timeout(2000)

        html = await page.content()
        soup = BeautifulSoup(html, "html.parser")

        listings = soup.select(".job-item, .jobitem, .jp")[:10]
        for item in listings:
            title_el = item.select_one("h2 a, .job-title a, h3 a")
            company_el = item.select_one(".company-name, .comp-name")
            location_el = item.select_one(".location, .loc")
            salary_el = item.select_one(".salary")
            desc_el = item.select_one(".job-desc, p")

            if title_el and company_el:
                link = title_el.get("href", "")
                if link and not link.startswith("http"):
                    link = f"https://www.rozee.pk{link}"

                jobs.append({
                    "title": title_el.get_text(separator=" ", strip=True),
                    "company": company_el.get_text(separator=" ", strip=True),
                    "location": location_el.get_text(separator=" ", strip=True) if location_el else location,
                    "salary": salary_el.get_text(separator=" ", strip=True) if salary_el else "Not specified",
                    "source": "Rozee.pk",
                    "source_url": link or url,
                    "description": desc_el.get_text(separator=" ", strip=True) if desc_el else ""
                })
    except Exception as e:
        print(f"Rozee scrape error: {e}")

    return jobs


async def scrape_indeed(page, keyword: str, location: str) -> list:
    jobs = []
    try:
        pk_location = location if "pakistan" in location.lower() else f"{location}, Pakistan"
        url = f"https://pk.indeed.com/jobs?q={keyword}&l={pk_location}&fromage=7"

        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_timeout(2000)

        html = await page.content()
        soup = BeautifulSoup(html, "html.parser")

        listings = soup.select(".job_seen_beacon, .resultContent")[:8]
        for item in listings:
            title_el = item.select_one(".jobTitle span, h2.jobTitle a span")
            company_el = item.select_one(".companyName")
            location_el = item.select_one(".companyLocation")
            salary_el = item.select_one(".salary-snippet-container")
            desc_el = item.select_one(".job-snippet")

            if title_el and company_el:
                jobs.append({
                    "title": title_el.get_text(separator=" ", strip=True),
                    "company": company_el.get_text(separator=" ", strip=True),
                    "location": location_el.get_text(separator=" ", strip=True) if location_el else pk_location,
                    "salary": salary_el.get_text(separator=" ", strip=True) if salary_el else "Not specified",
                    "source": "Indeed",
                    "source_url": url,
                    "description": desc_el.get_text(separator=" ", strip=True) if desc_el else ""
                })
    except Exception as e:
        print(f"Indeed scrape error: {e}")

    return jobs


async def scrape_linkedin(page, keyword: str, location: str) -> list:
    jobs = []
    try:
        pk_location = location if "pakistan" in location.lower() else f"{location}, Pakistan"
        url = f"https://www.linkedin.com/jobs/search/?keywords={keyword}&location={pk_location}&f_TPR=r604800&f_E=1%2C2"

        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_timeout(3000)

        html = await page.content()
        soup = BeautifulSoup(html, "html.parser")

        listings = soup.select(".base-card")[:8]
        for item in listings:
            title_el = item.select_one(".base-search-card__title")
            company_el = item.select_one(".base-search-card__subtitle")
            location_el = item.select_one(".job-search-card__location")
            link_el = item.select_one("a.base-card__full-link")

            if title_el and company_el:
                jobs.append({
                    "title": title_el.get_text(separator=" ", strip=True),
                    "company": company_el.get_text(separator=" ", strip=True),
                    "location": location_el.get_text(separator=" ", strip=True) if location_el else pk_location,
                    "salary": "Not specified",
                    "source": "LinkedIn",
                    "source_url": link_el.get("href") if link_el else url,
                    "description": ""
                })
    except Exception as e:
        print(f"LinkedIn scrape error: {e}")

    return jobs


async def search_all_jobs(keywords: list, locations: list, portals: list = None) -> list:
    """Main entry point — searches all portals, returns filtered Pakistan-only jobs."""
    if portals is None:
        portals = ["rozee", "indeed", "linkedin"]

    all_jobs = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        for keyword in keywords[:3]:
            for location in locations[:2]:
                if "rozee" in portals:
                    jobs = await scrape_rozee(page, keyword, location)
                    all_jobs.extend(jobs)

                if "indeed" in portals:
                    jobs = await scrape_indeed(page, keyword, location)
                    all_jobs.extend(jobs)

                if "linkedin" in portals:
                    jobs = await scrape_linkedin(page, keyword, location)
                    all_jobs.extend(jobs)

        await browser.close()

    # Strict Pakistan filter
    filtered = []
    rejected = 0
    for job in all_jobs:
        if is_pakistan_job(job["location"], job.get("description", "")):
            filtered.append(job)
        else:
            rejected += 1
            print(f"🚫 Rejected non-Pakistan job: {job['title']} @ {job['location']}")

    print(f"✅ Found {len(filtered)} Pakistan jobs | 🚫 Rejected {rejected}")
    return filtered


async def get_job_detail(url: str) -> dict:
    """Fetch full job description + extract email/phone from job detail page."""
    detail = {"description": "", "apply_email": None, "company_phone": None}

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await page.wait_for_timeout(2000)

            html = await page.content()
            soup = BeautifulSoup(html, "html.parser")

            desc_el = soup.select_one(".job-description, .jd-desc, #jobDescriptionText, .description__text")
            if desc_el:
                detail["description"] = desc_el.get_text(separator=" ", strip=True)[:2000]

            page_text = soup.get_text(separator=" ")

            email_match = re.search(r'[\w.-]+@[\w.-]+\.[a-zA-Z]{2,}', page_text)
            if email_match and "noreply" not in email_match.group().lower():
                detail["apply_email"] = email_match.group()

            phone_match = re.search(r'(?:\+92|0)[\s-]?3\d{2}[\s-]?\d{7}', page_text)
            if phone_match:
                detail["company_phone"] = phone_match.group()

            await browser.close()
    except Exception as e:
        print(f"Job detail fetch error: {e}")

    return detail
