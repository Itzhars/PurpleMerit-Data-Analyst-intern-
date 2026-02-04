import pandas as pd

# 1. Load data
input_file = 'urbanthreads_q4.csv'
output_file = 'urbanthreads_preprocessed.csv'

try:
    df = pd.read_csv(input_file)
    print(f"Loaded {input_file} with shape {df.shape}")

    # 2. Convert Dates
    date_cols = ['Order Date', 'Del Date', 'Ret Rec']
    for col in date_cols:
        # User requested to handle errors gracefully. errors='coerce' turns unparseable data to NaT
        df[col] = pd.to_datetime(df[col], errors='coerce')
        print(f"Converted {col} to datetime.")

    # 3. Clean Formatting
    
    # Standardize Type: "New" or "Returning" (fix capitalization)
    if 'Type' in df.columns:
        # Use str.capitalize() to map 'new' -> 'New', 'NEW' -> 'New', 'New' -> 'New'
        # But wait, 'Returning' -> 'Returning'. 'RETURNING' -> 'Returning'.
        # capitalize() does strictly First letter upper, rest lower.
        # "Returning" -> "Returning"
        # "new" -> "New"
        df['Type'] = df['Type'].str.capitalize()
        # Verify only allowed values remain
        print("Unique Types after cleaning:", df['Type'].unique())
    
    # Standardize Status: Fix typos like "Delievered" -> "Delivered"
    if 'Status' in df.columns:
        df['Status'] = df['Status'].replace({'Delievered': 'Delivered', 'delievered': 'Delivered'})
        print("Unique Statuses after cleaning:", df['Status'].unique())

    # Standardize Payment: Ensure consistent categories
    if 'Payment' in df.columns:
        # Strip whitespace to be safe
        df['Payment'] = df['Payment'].str.strip()
        # Ensure title case just in case? "Credit card" vs "Credit Card"
        # The user's data seemed to have Title Case. Let's enforce it or check consistency.
        # "UPI" should be "UPI" not "Upi".
        # So maybe just mapping common variants if they existed, but inspection showed they were clean.
        # I'll just strip for now as I didn't see major issues.
        print("Unique Payments after cleaning:", df['Payment'].unique())

    # Save
    df.to_csv(output_file, index=False)
    print(f"Saved processed data to {output_file}")

except Exception as e:
    print(f"An error occurred: {e}")
