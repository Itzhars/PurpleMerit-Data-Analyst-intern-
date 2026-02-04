import pandas as pd
import numpy as np

# Load data
df = pd.read_csv('urbanthreads_preprocessed.csv')

# Ensure date columns are datetime
date_cols = ['Order Date', 'Del Date', 'Ret Rec']
for col in date_cols:
    df[col] = pd.to_datetime(df[col], errors='coerce')

# Extract Month from Order Date (Format YYYY-MM)
df['Month'] = df['Order Date'].dt.to_period('M')

# --- 1. GENERAL SUMMARY ---

# GMV = Sum of Total (Prompt implies Total is Gross)
gmv = df['Total'].sum()

# Net Revenue = Total - (Total * Disc % / 100)
# Calculate Net for each row first
df['Discount Amount'] = df['Total'] * (df['Disc %'] / 100)
df['Net Revenue'] = df['Total'] - df['Discount Amount']
net_revenue = df['Net Revenue'].sum()

total_orders = len(df)
total_units = df['Qty'].sum()

# Return Rate = Count(Return="Yes") / Count(Status="Delivered")
# Note: Return="Yes" implies Status could be Delivered (and then Returned) or maybe RTO?
# Usually Returns happen after Delivery.
# Prompt says denominator is Count(Status="Delivered").
delivered_count = len(df[df['Status'] == 'Delivered'])
returned_count = len(df[df['Return?'] == 'Yes'])

return_rate = (returned_count / delivered_count * 100) if delivered_count > 0 else 0

# RTO Rate = Count(Status="RTO") / Count(All Shipped Orders)
# Assumption: Shipped = Delivered + RTO. (Cancelled is not shipped)
rto_count = len(df[df['Status'] == 'RTO'])
shipped_count = delivered_count + rto_count # Delivered + RTO
rto_rate = (rto_count / shipped_count * 100) if shipped_count > 0 else 0

general_metrics = pd.DataFrame([{
    "Total Orders": total_orders,
    "Total Units": total_units,
    "GMV": gmv,
    "Net Revenue": net_revenue,
    "Return Rate (%)": return_rate,
    "RTO Rate (%)": rto_rate
}])

print("--- General Summary ---")
print(general_metrics.T)

# --- 2. SEGMENTATION ANALYSIS ---

def calculate_rates(grouped_df):
    # This function expects a groupby object or iteration
    # But it's easier to iterate or use apply.
    # Analyzing per group: Return Rate (= Returns / Delivered_in_group)
    # RTO Rate (= RTOs / Shipped_in_group)
    # AOV (= GMV / Total_Orders_in_group)
    
    # Let's aggregate.
    # We need counts of: Total, Delivered, Returned, RTO, GMV.
    
    agg = grouped_df.agg(
        Total_Orders=('Order ID', 'count'),
        Delivered_Count=('Status', lambda x: (x == 'Delivered').sum()),
        RTO_Count=('Status', lambda x: (x == 'RTO').sum()),
        Returned_Count=('Return?', lambda x: (x == 'Yes').sum()),
        GMV=('Total', 'sum')
    )
    
    # Derived metrics
    agg['Shipped_Count'] = agg['Delivered_Count'] + agg['RTO_Count']
    
    agg['Return Rate (%)'] = (agg['Returned_Count'] / agg['Delivered_Count'] * 100).fillna(0)
    agg['RTO Rate (%)'] = (agg['RTO_Count'] / agg['Shipped_Count'] * 100).fillna(0)
    agg['AOV'] = (agg['GMV'] / agg['Total_Orders']).fillna(0)
    
    return agg

# By Month: Order Volume, Return Rate
by_month = calculate_rates(df.groupby('Month'))[['Total_Orders', 'Return Rate (%)']]
print("\n--- By Month ---")
print(by_month)

# By Customer Type: Return Rate, AOV
by_type = calculate_rates(df.groupby('Type'))[['Return Rate (%)', 'AOV']]
print("\n--- By Type ---")
print(by_type)

# By Order Source: Return Rate
by_source = calculate_rates(df.groupby('Source'))[['Return Rate (%)']]
print("\n--- By Source ---")
print(by_source)

# By Product Category: Return Rate
by_category = calculate_rates(df.groupby('Category'))[['Return Rate (%)']]
print("\n--- By Category ---")
print(by_category)

# By Payment Method: Return Rate, RTO Rate (specifically check COD vs others)
by_payment = calculate_rates(df.groupby('Payment'))[['Return Rate (%)', 'RTO Rate (%)']]
print("\n--- By Payment ---")
print(by_payment)

# Saving results
general_metrics.to_csv('analysis_general_summary.csv', index=False)
by_month.to_csv('analysis_by_month.csv')
by_type.to_csv('analysis_by_type.csv')
by_source.to_csv('analysis_by_source.csv')
by_category.to_csv('analysis_by_category.csv')
by_payment.to_csv('analysis_by_payment.csv')

print("\nSaved all analysis files.")
