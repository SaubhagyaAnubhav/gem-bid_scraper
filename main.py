import csv
import os
import json
from scraper import scrape
from cleaner import clean_data
from analyzer import analyze

def main():
    print("Starting GeM Procurement Scraper")
    with open('config.json', 'r') as f:
        CONFIG = json.load(f)
        
    # Phase 1-3: Scrape
    raw_data = scrape()
    if not raw_data:
        print("No data was extracted.")
        return
        
    # Phase 4: Clean and Normalize
    cleaned_data = clean_data(raw_data)
    
    if not cleaned_data:
        print("No valid records after cleaning.")
        return

    # Save to CSV
    output_file = CONFIG['output_file']
    output_dir = os.path.dirname(output_file)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
        
    # Determine CSV columns from the first record
    fieldnames = [
        "bid_id", "category", "buyer", "quantity", "bid_value", "award_date",
        "winner_name", "winner_price", "num_bidders", "vendor_name",
        "vendor_rank", "vendor_price", "status_flag"
    ]
    
    with open(output_file, mode='w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(cleaned_data)
        
    print(f"\nSuccess! Saved {len(cleaned_data)} records to {output_file}")
    
    # Phase 5: Analyze
    analyze(output_file)

if __name__ == "__main__":
    main()
