def clean_data(raw_data):
    print("Normalizing and cleaning data for final output...")
    cleaned_data = []

    for row in raw_data:
        # 1. Handle missing or inconsistent values
        for key in row:
            if row[key] is None or str(row[key]).strip() in ["", "None"]:
                row[key] = "N/A"

        # 2. Normalize vendor names
        if row.get("vendor_name") != "N/A":
            v_name = row["vendor_name"].upper()
            v_name = v_name.replace(" PRIVATE LIMITED", " PVT LTD").replace(" PVT. LTD.", " PVT LTD")
            v_name = v_name.replace(" LIMITED", " LTD").replace(" LTD.", " LTD")
            row["vendor_name"] = v_name.strip()
            
        if row.get("winner_name") != "N/A":
            w_name = row["winner_name"].upper()
            w_name = w_name.replace(" PRIVATE LIMITED", " PVT LTD").replace(" PVT. LTD.", " PVT LTD")
            w_name = w_name.replace(" LIMITED", " LTD").replace(" LTD.", " LTD")
            row["winner_name"] = w_name.strip()

        # 3. Anomaly detection (e.g., winner not lowest price)
        # We assume 'vendor_rank' indicates L1, L2 etc. 
        # If this row is the winner, but rank is not L1, flag it.
        # Note: In a real scenario we'd parse prices as floats, but string ranks are easier here.
        status_flag = "OK"
        if row["vendor_name"] == row["winner_name"] and row["vendor_name"] != "N/A":
            if row["vendor_rank"] != "N/A" and row["vendor_rank"] != "L1":
                status_flag = "Anomaly: Winner is not L1"
        
        row["status_flag"] = status_flag
        
        # Remove internal URL before outputting
        if "result_link" in row:
            del row["result_link"]

        cleaned_data.append(row)

    # 4. Detect duplicate vendors within the same bid
    # Group by bid_id
    bid_vendors = {}
    for row in cleaned_data:
        bid = row["bid_id"]
        ven = row["vendor_name"]
        if bid not in bid_vendors:
            bid_vendors[bid] = []
        bid_vendors[bid].append(ven)
        
    for row in cleaned_data:
        bid = row["bid_id"]
        ven = row["vendor_name"]
        if ven != "N/A" and bid_vendors[bid].count(ven) > 1:
            row["status_flag"] = "Anomaly: Duplicate Vendor"

    return cleaned_data
