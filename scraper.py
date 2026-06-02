import json
import time
import gspread
from google.oauth2.service_account import Credentials
from playwright.sync_api import sync_playwright
from datetime import datetime
import os

# ========== CONFIG ==========
WHOP_URL = "https://whop.com/joined/adaptiveai/exp_qKflWjDYZZhrP9/app/"
COOKIES_FILE = "cookies.json"
SHEET_ID = "1d0k6umwMWJkMKEyyBCJ5EcRa4yTFkxt6hWcx9Q8yCuY"
CREDS_FILE = "credentials.json"

# ========== GOOGLE SHEETS SETUP ==========
def get_sheet():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]
    creds = Credentials.from_service_account_file(CREDS_FILE, scopes=scopes)
    client = gspread.authorize(creds)
    sheet = client.open_by_key(SHEET_ID).sheet1
    return sheet

# ========== SCRAPE WHOP ==========
def scrape_whop():
    with open(COOKIES_FILE, "r") as f:
        cookies = json.load(f)

    # Sirf whop.com cookies filter karo
    whop_cookies = [c for c in cookies if "whop.com" in c.get("domain", "")]

    results = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()

        # Cookies set karo
        for cookie in whop_cookies:
            try:
                context.add_cookies([{
                    "name": cookie["name"],
                    "value": cookie["value"],
                    "domain": cookie["domain"],
                    "path": cookie.get("path", "/"),
                    "secure": cookie.get("secure", False),
                    "httpOnly": cookie.get("httpOnly", False),
                }])
            except:
                pass

        page = context.new_page()
        print(f"🌐 Opening: {WHOP_URL}")
        page.goto(WHOP_URL, wait_until="networkidle", timeout=60000)
        time.sleep(3)

        # Page content lo
        content = page.content()

        # Extract data
        try:
            # Creator name
            creator = page.query_selector("h1, .creator-name, [class*='creator']")
            creator_name = creator.inner_text() if creator else "Unknown"
        except:
            creator_name = "Unknown"

        try:
            # Budget
            budget_el = page.query_selector("[class*='budget'], [class*='Budget']")
            budget = budget_el.inner_text() if budget_el else "N/A"
        except:
            budget = "N/A"

        try:
            # Price per 1K
            price_el = page.query_selector("[class*='price'], [class*='reward'], [class*='rate']")
            price = price_el.inner_text() if price_el else "N/A"
        except:
            price = "N/A"

        try:
            # Requirements
            req_els = page.query_selector_all("[class*='requirement'], [class*='Requirement'], li")
            requirements = " | ".join([el.inner_text() for el in req_els[:10] if el.inner_text().strip()])
        except:
            requirements = "N/A"

        try:
            # Platform
            platform_el = page.query_selector("[class*='platform'], [class*='Platform']")
            platform = platform_el.inner_text() if platform_el else "YouTube"
        except:
            platform = "YouTube"

        # Get all text for manual check
        body_text = page.inner_text("body")

        # Extract $25/1K pattern
        import re
        price_match = re.search(r'\$(\d+)/1K', body_text)
        price_per_1k = f"${price_match.group(1)}/1K" if price_match else price

        budget_match = re.search(r'\$[\d,]+\s*budget', body_text, re.IGNORECASE)
        total_budget = budget_match.group(0) if budget_match else budget

        min_match = re.search(r'\$(\d+)\s*Min', body_text)
        max_match = re.search(r'\$(\d+(?:,\d+)?)\s*Max', body_text)
        min_earn = f"${min_match.group(1)}" if min_match else "N/A"
        max_earn = f"${max_match.group(1)}" if max_match else "N/A"

        result = {
            "Creator Name": creator_name,
            "Campaign URL": WHOP_URL,
            "Price per 1K": price_per_1k,
            "Total Budget": total_budget,
            "Min Earning": min_earn,
            "Max Earning": max_earn,
            "Platform": platform,
            "Requirements": requirements[:500],
            "Scraped At": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

        print(f"✅ Data extracted: {result}")
        results.append(result)

        browser.close()

    return results

# ========== SAVE TO SHEET ==========
def save_to_sheet(data):
    sheet = get_sheet()

    # Headers check
    existing = sheet.row_values(1)
    headers = ["Creator Name", "Campaign URL", "Price per 1K", "Total Budget",
               "Min Earning", "Max Earning", "Platform", "Requirements", "Scraped At"]

    if not existing or existing[0] != "Creator Name":
        sheet.insert_row(headers, 1)
        print("✅ Headers added")

    # Data add karo
    for item in data:
        row = [item.get(h, "") for h in headers]
        sheet.append_row(row)
        print(f"✅ Row added: {item['Creator Name']}")

# ========== MAIN ==========
if __name__ == "__main__":
    print("🚀 Whop Scraper Starting...")
    data = scrape_whop()
    if data:
        save_to_sheet(data)
        print("✅ Done! Data saved to Google Sheet")
    else:
        print("❌ No data extracted")
