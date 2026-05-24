# GeM Procurement Data Scraper Write-Up

## 1. Approach and Tools Used
The solution is built using **Python** and **Playwright**. Playwright is used instead of traditional requests/BeautifulSoup because the GeM portal (bidplus) heavily relies on JavaScript for rendering tables, handling pagination, and rendering popups/modals.

The architecture is split into modular components:
- **`scraper.py`**: Handles browser automation. It navigates to the portal, applies the required filters (Bid/RA, Awarded) using clicks, extracts the listing data, and then drills down to the bid result and evaluation details pages.
- **`cleaner.py`**: Normalizes vendor names to ensure consistency, sets fallback values for missing data, and implements anomaly detection logic (e.g., flagging duplicate vendors or if the winner's rank is not L1).
- **`analyzer.py`**: Computes the required summary insights directly from the cleaned output data.

## 2. Challenges Faced
- **Dynamic Content & Navigation**: The GeM portal loads data dynamically. Selecting "Bid/RA Status" reveals a hidden dropdown/checkbox for "Awarded". Explicit waits (`wait_for_timeout` and `wait_until="domcontentloaded"`) were necessary to ensure the DOM elements were interactive before acting.
- **Inconsistent Layouts**: Different bids may have slightly different results pages or evaluation tables. Broad text-based locators (e.g., `locator("text='Evaluation Details'")`) were used to locate buttons regardless of minor structural changes.

## 3. How Failures Are Handled
- **Try/Except Blocks**: Every data field extraction is wrapped in a `try/except` block. If an element (like the "Items" category or "Quantity") is missing, it falls back gracefully to `"N/A"`.
- **Fault Tolerance**: If drilling down to a bid's result page fails, the scraper logs the error but still saves the listing-level data for that bid.

## 4. What Would Break the Scraper
- **Major DOM Changes**: Changes to CSS class names (like `.card`, `.bid_no`), ID names of filters (like `#bidrastatus`), or restructuring of the Evaluation table would break the extraction logic.
- **Captchas/Anti-Bot Measures**: If the GeM portal introduces Cloudflare turnstiles or captchas, Playwright will get blocked unless additional human-in-the-loop or solver integrations are added.

## 5. Future Improvements
- Add proxy rotation and more human-like pointer movements to avoid IP blocking over larger scrapes.
- Parallelize the drill-down phase. Once the listing URLs are collected, they can be processed concurrently across multiple browser contexts to significantly speed up extraction.
