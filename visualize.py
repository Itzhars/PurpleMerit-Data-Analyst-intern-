import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import xlsxwriter

# Set style
sns.set_theme(style="whitegrid")
plt.rcParams.update({'figure.max_open_warning': 0})

# Load data
df = pd.read_csv('urbanthreads_preprocessed.csv')
for col in ['Order Date', 'Del Date', 'Ret Rec']:
    df[col] = pd.to_datetime(df[col], errors='coerce')

# Prepare Excel Writer
excel_file = 'urbanthreads_metrics.xlsx'
writer = pd.ExcelWriter(excel_file, engine='xlsxwriter')
workbook = writer.book

# --- VIZ 1: Weekly Order Volume (Bar) vs. Weekly Return Rate (Line) ---
# Resample by week (W-MON to start weeks on Monday, or just W)
# Diwali was Oct 28 - Nov 3 2024.
df['Week'] = df['Order Date'].dt.to_period('W-MON').dt.start_time

weekly_agg = df.groupby('Week').agg(
    Total_Orders=('Order ID', 'count'),
    Returns=('Return?', lambda x: (x == 'Yes').sum()),
    Delivered=('Status', lambda x: (x == 'Delivered').sum()) # Denominator for return rate usually delivered
).reset_index()

# If using 'Delivered' count as denominator for Rate:
# Note: Orders placed in Week X might be delivered in Week Y. 
# Prompt implies looking for lag. Simple approach: Returns matching order date week vs orders in that week.
# This gives "Cohort Return Rate".
weekly_agg['Return Rate'] = (weekly_agg['Returns'] / weekly_agg['Total_Orders'] * 100).fillna(0) # Using total orders for stability or Delivered?
# Let's stick to Delivered as per previous definition, but verifying if we have enough delivered in that week?
# Actually, if we group by Order Date, we validly calculate "What % of orders from this week were returned".
# So Denominator = Total Orders (or Shipped Orders) from that week is often better for cohort analysis. 
# Let's use Total_Orders for the cohort view which is standard for "After Diwali" lag analysis.
weekly_agg['Return Rate'] = (weekly_agg['Returns'] / weekly_agg['Total_Orders'] * 100).fillna(0)

fig1, ax1 = plt.subplots(figsize=(12, 6))

# Bar: Volume
sns.barplot(data=weekly_agg, x='Week', y='Total_Orders', color='skyblue', alpha=0.6, ax=ax1, label='Order Volume')
ax1.set_ylabel('Order Volume')
ax1.set_xlabel('Week Starting')
# Format x-axis dates
x_dates = weekly_agg['Week'].dt.strftime('%Y-%m-%d')
ax1.set_xticklabels(x_dates, rotation=45)

# Line: Rate
ax2 = ax1.twinx()
sns.lineplot(data=weekly_agg, x=ax1.get_xticks(), y='Return Rate', color='red', marker='o', ax=ax2, label='Return Rate')
ax2.set_ylabel('Return Rate (%)')

# Legend
lines, labels = ax1.get_legend_handles_labels()
lines2, labels2 = ax2.get_legend_handles_labels()
ax2.legend(lines + lines2, labels + labels2, loc='upper left')

plt.title('Weekly Order Volume vs Return Rate (Diwali Analysis)')
plt.tight_layout()
plt.savefig('viz1_weekly_orders.png')
plt.close()

# Save data to Excel
weekly_agg.to_excel(writer, sheet_name='Viz1_Data', index=False)


# --- VIZ 2: Return Rate by Product Category (Bar) + Avg Line ---
cat_agg = df.groupby('Category').agg(
    Total=('Order ID', 'count'),
    Returns=('Return?', lambda x: (x == 'Yes').sum())
).reset_index()
cat_agg['Return Rate'] = cat_agg['Returns'] / cat_agg['Total'] * 100
overall_avg = df[df['Return?'] == 'Yes'].shape[0] / len(df) * 100 
# Or delivered base? Let's stick to total for consistency in cohort or delivered base?
# Task 3 used "Delivered" base. Let's try to be consistent. 
# Re-calculating proper Return Rate (Returns / Delivered in Category).
cat_agg_del = df[df['Status'] == 'Delivered'].groupby('Category')['Order ID'].count().reset_index(name='Delivered_Count')
cat_agg = pd.merge(cat_agg, cat_agg_del, on='Category', how='left').fillna(0)
cat_agg['Return Rate'] = (cat_agg['Returns'] / cat_agg['Delivered_Count'] * 100).fillna(0)

# Overall Average based on Delivered
overall_delivered = len(df[df['Status'] == 'Delivered'])
overall_returned = len(df[df['Return?'] == 'Yes'])
overall_rate = (overall_returned / overall_delivered * 100) if overall_delivered else 0

fig2, ax = plt.subplots(figsize=(10, 6))
sns.barplot(data=cat_agg, x='Category', y='Return Rate', palette='viridis', ax=ax)
plt.axhline(overall_rate, color='red', linestyle='--', label=f'Avg: {overall_rate:.1f}%')
plt.ylabel('Return Rate (%)')
plt.title('Return Rate by Product Category')
plt.legend()
plt.tight_layout()
plt.savefig('viz2_category_returns.png')
plt.close()

cat_agg.to_excel(writer, sheet_name='Viz2_Data', index=False)


# --- VIZ 3: Return Reasons Breakdown (Pie/Bar) ---
# Filter for only Returned orders
returns_df = df[df['Return?'] == 'Yes']
reason_counts = returns_df['Reason'].value_counts().reset_index()
reason_counts.columns = ['Reason', 'Count']

fig3, ax = plt.subplots(figsize=(10, 6))
# Horizontal Bar is often more readable than Pie for text labels
sns.barplot(data=reason_counts, y='Reason', x='Count', palette='mako', ax=ax)
plt.title('Return Reasons Breakdown')
plt.xlabel('Count')
plt.tight_layout()
plt.savefig('viz3_return_reasons.png')
plt.close()

reason_counts.to_excel(writer, sheet_name='Viz3_Data', index=False)


# --- VIZ 4: Heatmap Return Rate by Customer Type vs Order Source ---
# Pivot: Index=Type, Columns=Source, Values=Return Rate
# We need robust calculation: Sum(Returns) / Sum(Delivered) for each cell.
heatmap_data = df.groupby(['Type', 'Source']).agg(
    Returns=('Return?', lambda x: (x == 'Yes').sum()),
    Delivered=('Status', lambda x: (x == 'Delivered').sum())
).reset_index()
heatmap_data['Return Rate'] = (heatmap_data['Returns'] / heatmap_data['Delivered'] * 100).fillna(0)

pivot_table = heatmap_data.pivot(index='Type', columns='Source', values='Return Rate')

plt.figure(figsize=(8, 6))
sns.heatmap(pivot_table, annot=True, fmt=".1f", cmap="Reds", cbar_kws={'label': 'Return Rate (%)'})
plt.title('Return Rate: Type vs Source')
plt.tight_layout()
plt.savefig('viz4_heatmap.png')
plt.close()

pivot_table.to_excel(writer, sheet_name='Viz4_Data')


# --- VIZ 5: Grouped Bar Return Rate & RTO Rate for COD vs Prepaid ---
# Define Segment
def get_payment_type(pymt):
    if pymt == 'COD': return 'COD'
    return 'Prepaid'

df['Payment_Group'] = df['Payment'].apply(get_payment_type)

group_agg = df.groupby('Payment_Group').agg(
    Total=('Order ID', 'count'),
    Delivered=('Status', lambda x: (x == 'Delivered').sum()),
    RTO=('Status', lambda x: (x == 'RTO').sum()),
    Returns=('Return?', lambda x: (x == 'Yes').sum())
).reset_index()

group_agg['Shipped'] = group_agg['Delivered'] + group_agg['RTO']
group_agg['Return Rate'] = (group_agg['Returns'] / group_agg['Delivered'] * 100).fillna(0)
group_agg['RTO Rate'] = (group_agg['RTO'] / group_agg['Shipped'] * 100).fillna(0)

# Melt for grouped bar
melted = group_agg.melt(id_vars='Payment_Group', value_vars=['Return Rate', 'RTO Rate'], var_name='Metric', value_name='Percentage')

plt.figure(figsize=(8, 6))
sns.barplot(data=melted, x='Payment_Group', y='Percentage', hue='Metric', palette='Set2')
plt.title('COD vs Prepaid: Return & RTO Rates')
plt.ylabel('Percentage (%)')
plt.tight_layout()
plt.savefig('viz5_cod_vs_prepaid.png')
plt.close()

group_agg.to_excel(writer, sheet_name='Viz5_Data', index=False)


# --- Insert Images into Excel ---
# Create a sheet for visualizations
viz_sheet = workbook.add_worksheet('Visualizations')
viz_sheet.write(0, 0, "Visualizations generated from analysis")

# Insert images with some spacing
viz_sheet.insert_image('A3', 'viz1_weekly_orders.png', {'x_scale': 0.5, 'y_scale': 0.5})
viz_sheet.insert_image('A20', 'viz2_category_returns.png', {'x_scale': 0.5, 'y_scale': 0.5})
viz_sheet.insert_image('A37', 'viz3_return_reasons.png', {'x_scale': 0.5, 'y_scale': 0.5})
viz_sheet.insert_image('M3', 'viz4_heatmap.png', {'x_scale': 0.5, 'y_scale': 0.5})
viz_sheet.insert_image('M20', 'viz5_cod_vs_prepaid.png', {'x_scale': 0.5, 'y_scale': 0.5})

writer.close()
print("Saved 5 PNG visualizations and urbanthreads_metrics.xlsx with embedded charts.")
