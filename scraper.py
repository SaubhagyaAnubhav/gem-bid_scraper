import time
import random
import json
import pathlib
import re
import urllib.request
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

CONFIG_PATH = pathlib.Path(__file__).parent / "config.json"
with open(CONFIG_PATH) as f:
    CONFIG = json.load(f)

LOG_PATH = pathlib.Path(__file__).parent / "failed_profiles.log"


def clean_text(text):
    if not text:
        return "N/A"
    return " ".join(str(text).split())


def fetch_html(url):
    """Fetch a page's raw HTML using urllib (bypasses Playwright bot detection)."""
    headers = {
        "User-Agent": CONFIG["user_agent"],
        "Referer": CONFIG["search_url"],
    }
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except Exception as e:
        print(f"  [fetch_html] Failed to fetch {url}: {e}")
        return None


def parse_listing_card(card_soup):
    """Parse a single card element from the listing page."""
    bid_data = {
        "bid_id": "N/A",
        "category": "N/A",
        "buyer": "N/A",
        "quantity": "N/A",
        "bid_value": "N/A",
        "award_date": "N/A",
        "winner_name": "N/A",
        "winner_price": "N/A",
        "num_bidders": "N/A",
        "vendor_name": "N/A",
        "vendor_rank": "N/A",
        "vendor_price": "N/A",
        "status_flag": "N/A",
        "result_link": "N/A",
    }

    # Bid Number
    bid_no_el = card_soup.select_one(".bid_no a")
    if bid_no_el:
        bid_data["bid_id"] = bid_no_el.text.strip()

    # Category (Items) — use data-content popover attribute for full list
    for row in card_soup.select("div.row"):
        strong = row.select_one("strong")
        if strong and "Items:" in strong.text:
            a_tag = row.select_one("a")
            if a_tag:
                bid_data["category"] = a_tag.get("data-content") or a_tag.text.strip()
            else:
                # plain text (no link), grab the text after the strong
                raw = row.text.replace("Items:", "").strip()
                if raw:
                    bid_data["category"] = clean_text(raw)
            break

    # Quantity
    for row in card_soup.select("div.row"):
        strong = row.select_one("strong")
        if strong and "Quantity:" in strong.text:
            qty_text = row.text.replace("Quantity:", "").strip()
            bid_data["quantity"] = clean_text(qty_text)
            break

    # Buyer (Department Name And Address)
    for row in card_soup.select("div.row"):
        strong = row.select_one("strong")
        if strong and "Department Name And Address:" in strong.text:
            col = row.find_parent("div", class_=lambda x: x and "col-md-" in x)
            if col:
                texts = []
                for child_row in col.select("div.row"):
                    if not child_row.select_one("strong"):
                        texts.append(child_row.get_text(" ", strip=True))
                buyer_text = " ".join(texts).strip()
                bid_data["buyer"] = clean_text(buyer_text) if buyer_text else "N/A"
            break

    # Result link
    result_a = card_soup.select_one("a[href*='/getBidResultView']")
    if result_a:
        bid_data["result_link"] = CONFIG["base_domain"] + result_a["href"]

    return bid_data


def parse_result_page(html, bid_data):
    """
    Parse the bid result page HTML (fetched via urllib, not Playwright).
    Extracts bid-level fields + one record per vendor for denormalization.
    Returns a list of vendor-level dicts.
    """
    soup = BeautifulSoup(html, "html.parser")
    records = []

    # --- Bid-level fields from the first panel (BID DETAILS) ---
    # Quantity is already on the listing; cross-check from details page too
    qty_el = soup.select_one("p strong:-soup-contains('Quantity:'), p:has(strong)")
    # Use BeautifulSoup find instead
    for p_tag in soup.select("p"):
        strong = p_tag.find("strong")
        if strong and "Quantity:" in strong.text:
            qty_val = p_tag.text.replace("Quantity:", "").strip()
            if qty_val:
                bid_data["quantity"] = clean_text(qty_val)
            break

    # --- Financial Evaluation table: Sellers Qualified Financially ---
    financial_table = None
    for label in soup.find_all("label"):
        if "Sellers Qualified Financially" in label.text:
            # The table follows the label in the DOM
            financial_table = label.find_next("table")
            break

    vendor_rows = []
    if financial_table:
        tbody = financial_table.find("tbody")
        if tbody:
            for tr in tbody.find_all("tr"):
                tds = tr.find_all("td")
                if len(tds) >= 4:
                    # Columns: S.No | Seller Name | Offered Item | Total Price | Rank
                    seller_name_td = tds[1]
                    price_td = tds[3]
                    rank_td = tds[4] if len(tds) >= 5 else None

                    # Seller name is inside a span.cid or direct text
                    seller_span = seller_name_td.find("span", class_="cid") if seller_name_td else None
                    if seller_span:
                        v_name = clean_text(seller_span.text)
                    else:
                        # fallback: grab first <span> with font-size style
                        seller_span = seller_name_td.find("span") if seller_name_td else None
                        v_name = clean_text(seller_span.text) if seller_span else clean_text(seller_name_td.text if seller_name_td else "")

                    # Price is inside span.bid_price
                    price_span = price_td.find("span", class_="bid_price") if price_td else None
                    v_price = clean_text(price_span.text) if price_span else clean_text(price_td.text if price_td else "")

                    # Rank is a <strong> inside the td
                    rank_strong = rank_td.find("strong") if rank_td else None
                    v_rank = clean_text(rank_strong.text) if rank_strong else (clean_text(rank_td.text) if rank_td else "N/A")

                    if v_name and v_name != "N/A":
                        vendor_rows.append({
                            "vendor_name": v_name,
                            "vendor_price": v_price,
                            "vendor_rank": v_rank,
                        })

    # Num bidders = count of rows in financial table (or technical table if financial empty)
    if vendor_rows:
        bid_data["num_bidders"] = str(len(vendor_rows))

    # Winner = L1 ranked vendor
    for v in vendor_rows:
        if v["vendor_rank"] == "L1":
            bid_data["winner_name"] = v["vendor_name"]
            bid_data["winner_price"] = v["vendor_price"]
            bid_data["bid_value"] = v["vendor_price"]
            break

    # Build one record per vendor (denormalized)
    if vendor_rows:
        for v in vendor_rows:
            record = bid_data.copy()
            record["vendor_name"] = v["vendor_name"]
            record["vendor_price"] = v["vendor_price"]
            record["vendor_rank"] = v["vendor_rank"]
            records.append(record)
    else:
        # No vendor table found — push a single bid-level record
        records.append(bid_data.copy())

    return records


def scrape():
    raw_bids = []
    seen_bids = set()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(user_agent=CONFIG["user_agent"])
        page = context.new_page()

        print("Navigating to GeM Bids Portal...")
        page.goto(CONFIG["search_url"], wait_until="domcontentloaded", timeout=60000)

        # Apply filters
        print("Applying filters (Status -> Bid/RA, Outcome -> Awarded)...")
        try:
            page.locator(CONFIG["selectors"]["bid_status_checkbox"]).click(timeout=10000)
            page.wait_for_timeout(2000)
            page.locator(CONFIG["selectors"]["bid_awarded_checkbox"]).click(timeout=10000)
            page.wait_for_timeout(5000)
        except Exception as e:
            print(f"Failed to apply filters: {e}")
            browser.close()
            return []

        # Phase 1: Get the rendered HTML after filtering, parse with BeautifulSoup
        print("Phase 1: Parsing listing cards from rendered page...")
        html = page.content()
        soup = BeautifulSoup(html, "html.parser")
        cards = soup.select("div.card")
        print(f"  Found {len(cards)} cards on first page.")

        for card in cards:
            if len(raw_bids) >= CONFIG["target_records"]:
                break
            bid_data = parse_listing_card(card)
            if bid_data["bid_id"] == "N/A" or bid_data["bid_id"] in seen_bids:
                continue
            seen_bids.add(bid_data["bid_id"])
            raw_bids.append(bid_data)

        print(f"Collected {len(raw_bids)} listings.")
        browser.close()

    # Phase 2 & 3: Fetch result pages directly via urllib (bypass bot detection)
    print("\nPhase 2 & 3: Fetching bid result details via direct HTTP...")
    all_records = []

    for idx, bid in enumerate(raw_bids):
        print(f"  [{idx+1}/{len(raw_bids)}] {bid['bid_id']} ...", end=" ")
        if bid["result_link"] == "N/A":
            print("(no result link, skipping)")
            all_records.append(bid)
            continue

        html = fetch_html(bid["result_link"])
        if not html:
            print("(fetch failed)")
            all_records.append(bid)
            continue

        # Check if it's a valid result page (has financial evaluation section)
        if "Sellers Qualified Financially" not in html and "FINANCIAL EVALUATION" not in html:
            print("(result page has no evaluation data)")
            all_records.append(bid)
            continue

        records = parse_result_page(html, bid.copy())
        print(f"found {len(records)} vendor row(s).")
        all_records.extend(records)

        # Polite delay
        time.sleep(random.uniform(CONFIG["delays"]["min"], CONFIG["delays"]["max"]))

    return all_records
