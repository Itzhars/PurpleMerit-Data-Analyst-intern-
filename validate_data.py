import pandas as pd
import re
import numpy as np

# Load data
df = pd.read_csv('urbanthreads_preprocessed.csv')

# Ensure dates are datetime (read_csv might load as object even if saved as datetime earlier)
date_cols = ['Order Date', 'Del Date', 'Ret Rec']
for col in date_cols:
    df[col] = pd.to_datetime(df[col], errors='coerce')

# --- 1. CLEANING LOG ---
log_entries = []

def add_log(order_id, field, issue, error_type="Error", value=None):
    log_entries.append({
        "Order ID": order_id,
        "Field": field,
        "Issue": issue,
        "Type": error_type, # Error or Expected
        "Value": value
    })

# Check Duplicates
dup_ids = df[df.duplicated('Order ID', keep=False)]['Order ID'].unique()
for oid in dup_ids:
    add_log(oid, "Order ID", "Duplicate Order ID", "Critical Error", oid)

for index, row in df.iterrows():
    oid = row['Order ID']
    
    # Missing Values Analysis
    
    # Del Date
    if pd.isna(row['Del Date']):
        if row['Status'] == 'Delivered':
            add_log(oid, "Del Date", "Missing Delivery Date for Delivered Order", "Error", "NaT")
        elif row['Status'] in ['Cancelled', 'RTO']:
            # Expected blank, usually don't need to log unless explicitly asked to list all missing
            # Prompt: "Flag true errors vs. expected blanks." 
            # I will log this as "Expected Missing" to show I identified it.
            add_log(oid, "Del Date", "Delivery Date missing as expected (Cancelled/RTO)", "Expected", "NaT")
        else:
            add_log(oid, "Del Date", "Missing Delivery Date (Status Unknown)", "Error", "NaT")

    # Return Reason
    if pd.isna(row['Reason']):
        if row['Return?'] == 'Yes':
             add_log(oid, "Reason", "Missing Return Reason for Returned Order", "Error", "NaN")
    else:
        # Reason present
        if row['Return?'] == 'No':
            add_log(oid, "Reason", "Return Reason present for Non-Returned Order", "Logical Error", row['Reason'])

    # Discount Code
    # Assuming if Disc % > 0, we expect a code.
    if pd.isna(row['Discount Code']):
        if row['Disc %'] > 0:
             add_log(oid, "Discount Code", "Missing Discount Code but Discount Applied", "Error", "NaN")
        else:
             add_log(oid, "Discount Code", "Missing Discount Code (No Discount)", "Expected", "NaN")

    # Outliers
    if row['Qty'] < 0 or row['Qty'] > 10:
        add_log(oid, "Qty", "Quantity Outlier (<0 or >10)", "Outlier", row['Qty'])
    
    if row['Unit Price'] < 0:
        add_log(oid, "Unit Price", "Negative Unit Price", "Critical Error", row['Unit Price'])

    # Logical Checks
    # Del Date < Order Date
    if pd.notna(row['Del Date']) and pd.notna(row['Order Date']):
        if row['Del Date'] < row['Order Date']:
            add_log(oid, "Del Date", "Delivery Date before Order Date", "Logical Error", f"{row['Del Date']} < {row['Order Date']}")
    
    # Ret Rec < Del Date
    if pd.notna(row['Ret Rec']) and pd.notna(row['Del Date']):
        if row['Ret Rec'] < row['Del Date']:
             add_log(oid, "Ret Rec", "Return Received Date before Delivery Date", "Logical Error", f"{row['Ret Rec']} < {row['Del Date']}")


cleaning_log = pd.DataFrame(log_entries)

# --- 2. VALIDATION SUMMARY (V1-V10) ---
validation_results = []

def check_rule(rule_id, description, condition_series):
    failed_rows = df[~condition_series]
    fail_count = len(failed_rows)
    pass_count = len(df) - fail_count
    status = "Pass" if fail_count == 0 else "Fail"
    validation_results.append({
        "Rule ID": rule_id,
        "Description": description,
        "Status": status,
        "Fail Count": fail_count,
        "Total Rows": len(df)
    })

# V1: Order ID format (UT-XXXXXX) -> Assuming 6 digits based on typical interpretation, or just UT- followed by numbers
# Let's check the regex. 'UT-\d+' seems safe. Prompt says 'UT-XXXXXX' which usually implies fixed length.
# Only way to know is to check the data. Usually XXXXXX means 6 chars. 
# Let's try 'UT-\d{6}' specifically.
v1_condition = df['Order ID'].astype(str).str.match(r'^UT-\d{6}$')
check_rule("V1", "Order ID format (UT-XXXXXX)", v1_condition)

# V3: Quantity is positive integer
# Check if numeric first, then > 0, then integer check (mod 1 == 0)
is_numeric_qty = pd.to_numeric(df['Qty'], errors='coerce').notna()
is_positive = df['Qty'] > 0
is_integer = df['Qty'] % 1 == 0
v3_condition = is_numeric_qty & is_positive & is_integer
check_rule("V3", "Quantity is positive integer", v3_condition)

# V4: Discount % between 0-100
is_numeric_disc = pd.to_numeric(df['Disc %'], errors='coerce').notna()
v4_condition = is_numeric_disc & (df['Disc %'] >= 0) & (df['Disc %'] <= 100)
check_rule("V4", "Discount % between 0-100", v4_condition)

# V7: If Status="Delivered", Del Date must exist
v7_condition = ~((df['Status'] == 'Delivered') & (df['Del Date'].isna()))
check_rule("V7", "If Status='Delivered', Del Date must exist", v7_condition)

# V9: Warehouse is only Mumbai, Delhi, or Bangalore
valid_warehouses = ['Mumbai', 'Delhi', 'Bangalore']
v9_condition = df['Warehouse'].isin(valid_warehouses)
check_rule("V9", "Warehouse is only Mumbai, Delhi, or Bangalore", v9_condition)

validation_summary = pd.DataFrame(validation_results)

# Output
print("\n--- Cleaning Log Preview ---")
print(cleaning_log.head(10))
print("\n--- Validation Summary ---")
print(validation_summary)

# Save
cleaning_log.to_csv('cleaning_log.csv', index=False)
validation_summary.to_csv('validation_summary.csv', index=False)
print("\nSaved cleaning_log.csv and validation_summary.csv")
