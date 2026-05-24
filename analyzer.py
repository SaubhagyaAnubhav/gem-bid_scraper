import csv
import sys
from collections import Counter

def analyze(csv_path):
    print("\n--- Summary Insights ---")
    try:
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            data = list(reader)
    except FileNotFoundError:
        print(f"Error: Could not find {csv_path}")
        return

    if not data:
        print("Dataset is empty.")
        return

    bids = {}
    winners = []
    
    for row in data:
        bid = row['bid_id']
        if bid not in bids:
            bids[bid] = {
                'num_bidders': 0,
                'prices': {}
            }
        
        # safely parse number of bidders
        if row['num_bidders'] != 'N/A':
            try:
                bids[bid]['num_bidders'] = int(row['num_bidders'])
            except:
                pass
                
        # collect prices by rank
        if row['vendor_rank'] != 'N/A' and row['vendor_price'] != 'N/A':
            try:
                # remove currency symbols and commas
                clean_price = row['vendor_price'].replace('₹', '').replace(',', '').strip()
                bids[bid]['prices'][row['vendor_rank']] = float(clean_price)
            except:
                pass
                
        # collect winner
        if row['winner_name'] != 'N/A':
            winners.append(row['winner_name'])

    # 1. % of bids with > 3 participants
    total_bids = len(bids)
    bids_gt_3 = sum(1 for b in bids.values() if b['num_bidders'] > 3)
    if total_bids > 0:
        pct_gt_3 = (bids_gt_3 / total_bids) * 100
        print(f"1. Bids with > 3 participants: {pct_gt_3:.1f}% ({bids_gt_3}/{total_bids})")
    else:
        print("1. Bids with > 3 participants: N/A (No valid bids found)")

    # 2. Gap between L1 and L2 pricing
    print("2. Price Gap between L1 and L2:")
    gap_found = False
    for bid_id, details in bids.items():
        if 'L1' in details['prices'] and 'L2' in details['prices']:
            l1 = details['prices']['L1']
            l2 = details['prices']['L2']
            gap = l2 - l1
            pct_gap = (gap / l1) * 100 if l1 > 0 else 0
            print(f"   - {bid_id}: L2 is {pct_gap:.1f}% more expensive than L1 (Gap: ₹{gap:.2f})")
            gap_found = True
    if not gap_found:
        print("   - No bids found with both L1 and L2 price data.")

    # 3. Patterns in repeat winners
    print("3. Repeat Winners Patterns:")
    if winners:
        # Since 'winners' contains duplicates per row for the same bid, we should deduplicate by bid first
        unique_winners_by_bid = set()
        for row in data:
            if row['winner_name'] != 'N/A':
                unique_winners_by_bid.add((row['bid_id'], row['winner_name']))
        
        actual_winners = [w for b, w in unique_winners_by_bid]
        counts = Counter(actual_winners)
        repeats = {k: v for k, v in counts.items() if v > 1}
        if repeats:
            for w, count in sorted(repeats.items(), key=lambda item: item[1], reverse=True):
                print(f"   - {w} won {count} bids")
        else:
            print("   - No repeat winners found.")
    else:
        print("   - No winner data available.")

if __name__ == "__main__":
    analyze("data/gem_bids_data.csv")
