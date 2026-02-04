import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import xlsxwriter
import datetime

# --- CONFIGURATION ---
INPUT_FILE = 'urbanthreads_q4.csv'
OUTPUT_FILENAME = 'Data Analyst Intern_Harshvardhan_February2026.xlsx'
CANDIDATE_NAME = "Harshvardhan"

# Set plotting style
sns.set_theme(style="whitegrid")
plt.rcParams.update({'figure.max_open_warning': 0})

def load_and_preprocess(filepath):
    print("--- Step 1: Loading & Preprocessing ---")
    try:
        df = pd.read_csv(filepath)
    except FileNotFoundError:
        print(f"Error: File {filepath} not found.")
        return None

    # Date Conversions
    date_cols = ['Order Date', 'Del Date', 'Ret Rec']
    for col in date_cols:
        df[col] = pd.to_datetime(df[col], errors='coerce')

    # Formatting
    if 'Type' in df.columns:
        df['Type'] = df['Type'].str.capitalize()
    
    if 'Status' in df.columns:
        df['Status'] = df['Status'].replace({'Delievered': 'Delivered', 'delievered': 'Delivered'})
    
    if 'Payment' in df.columns:
        df['Payment'] = df['Payment'].str.strip()

    return df

def generate_validation_and_log(df):
    print("--- Step 2: Cleaning Log & Validation ---")
    log_entries = []
    
    def add_log(oid, field, issue, error_type, value=None):
        log_entries.append({
            "Order ID": oid, "Field": field, "Issue": issue, "Type": error_type, "Value": value
        })

    # Duplicates
    dup_ids = df[df.duplicated('Order ID', keep=False)]['Order ID'].unique()
    for oid in dup_ids:
        add_log(oid, "Order ID", "Duplicate Order ID", "Critical Error", oid)

    # Row-wise checks
    for index, row in df.iterrows():
        oid = row['Order ID']
        
        # Missing Del Date
        if pd.isna(row['Del Date']):
            if row['Status'] == 'Delivered':
                add_log(oid, "Del Date", "Missing Delivery Date for Delivered Order", "Error", "NaT")
            elif row['Status'] in ['Cancelled', 'RTO']:
                add_log(oid, "Del Date", "Delivery Date missing as expected (Cancelled/RTO)", "Expected", "NaT")
            else:
                add_log(oid, "Del Date", "Missing Delivery Date (Status Unknown)", "Error", "NaT")

        # Return Reason
        if pd.isna(row['Reason']):
            if row['Return?'] == 'Yes':
                 add_log(oid, "Reason", "Missing Return Reason for Returned Order", "Error", "NaN")
        else:
            if row['Return?'] == 'No':
                add_log(oid, "Reason", "Return Reason present for Non-Returned Order", "Logical Error", row['Reason'])

        # Discount Code
        if pd.isna(row['Discount Code']):
            if row['Disc %'] > 0:
                 add_log(oid, "Discount Code", "Missing Discount Code but Discount Applied", "Error", "NaN")
        
        # Outliers
        if row['Qty'] < 0 or row['Qty'] > 10:
            add_log(oid, "Qty", "Quantity Outlier (<0 or >10)", "Outlier", row['Qty'])
        if row['Unit Price'] < 0:
            add_log(oid, "Unit Price", "Negative Unit Price", "Critical Error", row['Unit Price'])

        # Logical
        if pd.notna(row['Del Date']) and pd.notna(row['Order Date']):
            if row['Del Date'] < row['Order Date']:
                add_log(oid, "Del Date", "Delivery Date before Order Date", "Logical Error", f"{row['Del Date']} < {row['Order Date']}")
        if pd.notna(row['Ret Rec']) and pd.notna(row['Del Date']):
            if row['Ret Rec'] < row['Del Date']:
                 add_log(oid, "Ret Rec", "Return Received Date before Delivery Date", "Logical Error", f"{row['Ret Rec']} < {row['Del Date']}")

    cleaning_log = pd.DataFrame(log_entries)

    # Validation Summary
    validation_results = []
    def check_rule(rule_id, desc, cond):
        failed = len(df[~cond])
        status = "Pass" if failed == 0 else "Fail"
        validation_results.append({
            "Rule ID": rule_id, "Description": desc, "Status": status, "Fail Count": failed, "Total Rows": len(df)
        })

    # V1: Order ID format (UT-XXXXXX)
    v1 = df['Order ID'].astype(str).str.match(r'^UT-\d{6}$')
    check_rule("V1", "Order ID format (UT-XXXXXX)", v1)

    # V3: Qty > 0 and int
    v3 = (pd.to_numeric(df['Qty'], errors='coerce').notna()) & (df['Qty'] > 0) & (df['Qty'] % 1 == 0)
    check_rule("V3", "Quantity is positive integer", v3)

    # V4: Disc % 0-100
    v4 = (df['Disc %'] >= 0) & (df['Disc %'] <= 100)
    check_rule("V4", "Discount % between 0-100", v4)

    # V7: Status Delivered -> Del Date exists
    v7 = ~((df['Status'] == 'Delivered') & (df['Del Date'].isna()))
    check_rule("V7", "If Status='Delivered', Del Date must exist", v7)

    # V9: Warehouse
    v9 = df['Warehouse'].isin(['Mumbai', 'Delhi', 'Bangalore'])
    check_rule("V9", "Warehouse is only Mumbai, Delhi, or Bangalore", v9)

    validation_summary = pd.DataFrame(validation_results)
    return cleaning_log, validation_summary

def perform_analysis(df):
    print("--- Step 3: Analysis & KPI Calculations ---")
    
    # General Summary
    total_orders = len(df)
    total_units = df['Qty'].sum()
    gmv = df['Total'].sum()
    
    # Net Revenue
    df['Discount Amount'] = df['Total'] * (df['Disc %'] / 100)
    df['Net Revenue'] = df['Total'] - df['Discount Amount']
    net_revenue = df['Net Revenue'].sum()
    
    # Rates
    delivered_count = len(df[df['Status'] == 'Delivered'])
    returned_count = len(df[df['Return?'] == 'Yes'])
    rto_count = len(df[df['Status'] == 'RTO'])
    shipped_count = delivered_count + rto_count
    
    return_rate = (returned_count / delivered_count * 100) if delivered_count else 0
    rto_rate = (rto_count / shipped_count * 100) if shipped_count else 0 # Denominator "All Shipped Orders"
    
    summary = pd.DataFrame([{
        "Total Orders": total_orders,
        "Total Units": total_units,
        "GMV": gmv,
        "Net Revenue": net_revenue,
        "Return Rate (%)": return_rate,
        "RTO Rate (%)": rto_rate
    }])

    # Pre-calculate helper for aggregations
    def calc_rates(grp):
        d = grp[grp['Status']=='Delivered'].count()['Order ID'] if 'Delivered' in grp['Status'].values else 0
        r = grp[grp['Return?']=='Yes'].count()['Order ID'] if 'Yes' in grp['Return?'].values else 0
        # If using group object, need careful filtering.
        # Actually easier to use apply on custom function or aggregate manually.
        pass
    
    # We will use the aggregation pattern
    # Add helper columns for easy summing
    df['Is_Returned'] = (df['Return?'] == 'Yes').astype(int)
    df['Is_Delivered'] = (df['Status'] == 'Delivered').astype(int)
    df['Is_RTO'] = (df['Status'] == 'RTO').astype(int)
    df['Is_Shipped'] = df['Is_Delivered'] + df['Is_RTO']

    def agg_metrics(x):
        delivered = x['Is_Delivered'].sum()
        returned = x['Is_Returned'].sum()
        rto = x['Is_RTO'].sum()
        shipped = x['Is_Shipped'].sum()
        gmv = x['Total'].sum()
        count = x['Order ID'].count()
        
        ret_rate = (returned / delivered * 100) if delivered > 0 else 0
        rto_rate = (rto / shipped * 100) if shipped > 0 else 0
        aov = (gmv / count) if count > 0 else 0
        
        return pd.Series({
            'Order Volume': count,
            'Return Rate (%)': ret_rate,
            'RTO Rate (%)': rto_rate,
            'AOV': aov
        })

    # By Month
    df['Month'] = df['Order Date'].dt.to_period('M')
    by_month = df.groupby('Month').apply(agg_metrics)[['Order Volume', 'Return Rate (%)']]
    
    # By Type
    by_type = df.groupby('Type').apply(agg_metrics)[['Return Rate (%)', 'AOV']]
    
    # By Source
    by_source = df.groupby('Source').apply(agg_metrics)[['Return Rate (%)']]
    
    # By Category
    by_category = df.groupby('Category').apply(agg_metrics)[['Return Rate (%)']]
    
    # By Payment
    by_payment = df.groupby('Payment').apply(agg_metrics)[['Return Rate (%)', 'RTO Rate (%)']]

    return summary, by_month, by_type, by_source, by_category, by_payment

def generate_visualizations(df):
    print("--- Step 4: Visualizations ---")
    
    # Viz 1: Weekly Volume vs Return Rate
    df['Week'] = df['Order Date'].dt.to_period('W-MON').dt.start_time
    weekly = df.groupby('Week').apply(lambda x: pd.Series({
        'Volume': x['Order ID'].count(),
        'Returns': (x['Return?'] == 'Yes').sum(),
        'Delivered': (x['Status'] == 'Delivered').sum() # Or use Total for cohort view
    })).reset_index()
    # Using Total Orders as denominator for cohort return rate to match typical "Orders from this week returned" logic
    # Or strict definition: Returns / Delivered. Sticking to strictly consistent formula with analysis section:
    # Analysis used Returns / Delivered. But for a time-series lag check, cohort is often implied.
    # I will standardise on Returns / Delivered (if Delivered > 0) to match the Definition in Step 3.
    weekly['Return Rate'] = (weekly['Returns'] / weekly['Delivered'] * 100).fillna(0)

    fig1, ax1 = plt.subplots(figsize=(10, 6))
    sns.barplot(data=weekly, x='Week', y='Volume', color='skyblue', alpha=0.6, ax=ax1, label='Volume')
    ax2 = ax1.twinx()
    sns.lineplot(data=weekly, x=ax1.get_xticks(), y='Return Rate', color='red', marker='o', ax=ax2, label='Return Rate')
    ax1.set_xticklabels(weekly['Week'].dt.strftime('%Y-%m-%d'), rotation=45)
    plt.title('Viz 1: Weekly Order Volume vs Return Rate')
    plt.tight_layout()
    plt.savefig('final_viz1.png')
    plt.close()

    # Viz 2: Category Return Rate
    cat_data = df.groupby('Category').apply(lambda x: (x['Return?']=='Yes').sum() / (x['Status']=='Delivered').sum() * 100 if (x['Status']=='Delivered').sum() > 0 else 0).reset_index(name='Return Rate')
    overall_avg = len(df[df['Return?']=='Yes']) / len(df[df['Status']=='Delivered']) * 100
    
    plt.figure(figsize=(10,6))
    sns.barplot(data=cat_data, x='Category', y='Return Rate', palette='viridis')
    plt.axhline(overall_avg, color='red', linestyle='--', label=f'Avg: {overall_avg:.1f}%')
    plt.title('Viz 2: Return Rate by Category')
    plt.legend()
    plt.tight_layout()
    plt.savefig('final_viz2.png')
    plt.close()

    # Viz 3: Return Reasons
    reasons = df[df['Return?']=='Yes']['Reason'].value_counts().reset_index()
    reasons.columns = ['Reason', 'Count']
    plt.figure(figsize=(10,6))
    sns.barplot(data=reasons, y='Reason', x='Count', palette='mako')
    plt.title('Viz 3: Return Reasons Breakdown')
    plt.tight_layout()
    plt.savefig('final_viz3.png')
    plt.close()

    # Viz 4: Heatmap
    heatmap_data = df.groupby(['Type', 'Source']).apply(lambda x: (x['Return?']=='Yes').sum() / (x['Status']=='Delivered').sum() * 100 if (x['Status']=='Delivered').sum() > 0 else 0).unstack()
    plt.figure(figsize=(8,6))
    sns.heatmap(heatmap_data, annot=True, fmt=".1f", cmap="Reds")
    plt.title('Viz 4: Return Rate Heatmap (Type vs Source)')
    plt.tight_layout()
    plt.savefig('final_viz4.png')
    plt.close()

    # Viz 5: COD vs Prepaid
    df['Pay_Group'] = df['Payment'].apply(lambda x: 'COD' if x=='COD' else 'Prepaid')
    
    def pay_metrics(x):
        ret = (x['Return?']=='Yes').sum() / (x['Status']=='Delivered').sum() * 100 if (x['Status']=='Delivered').sum() else 0
        shipped = (x['Status'].isin(['Delivered', 'RTO'])).sum()
        rto = (x['Status']=='RTO').sum() / shipped * 100 if shipped else 0
        return pd.Series({'Return Rate': ret, 'RTO Rate': rto})
        
    pay_comp = df.groupby('Pay_Group').apply(pay_metrics).reset_index().melt(id_vars='Pay_Group', var_name='Metric', value_name='Rate')
    
    plt.figure(figsize=(8,6))
    sns.barplot(data=pay_comp, x='Pay_Group', y='Rate', hue='Metric', palette='Set2')
    plt.title('Viz 5: COD vs Prepaid Rates')
    plt.tight_layout()
    plt.savefig('final_viz5.png')
    plt.close()

def save_to_excel(df, cleaning_log, validation_summary, analysis_dfs, output_file):
    print(f"--- Step 5: Excel Export to {output_file} ---")
    writer = pd.ExcelWriter(output_file, engine='xlsxwriter')
    
    # Sheet 1: Cleaning Log
    cleaning_log.to_excel(writer, sheet_name='Cleaning Log', index=False)
    
    # Sheet 2: Validation
    validation_summary.to_excel(writer, sheet_name='Validation', index=False)
    
    # Sheet 3: Analysis
    # Write multiple tables to same sheet with spacing
    sheet_an = 'Analysis'
    row = 0
    
    analysis_dfs[0].to_excel(writer, sheet_name=sheet_an, startrow=row, index=False) # General Summary
    writer.sheets[sheet_an].write(row-1 if row>0 else 0, 0, "General Summary")
    row += analysis_dfs[0].shape[0] + 4
    
    analysis_dfs[1].to_excel(writer, sheet_name=sheet_an, startrow=row) # By Month
    writer.sheets[sheet_an].write(row-1, 0, "By Month")
    row += analysis_dfs[1].shape[0] + 4
    
    analysis_dfs[2].to_excel(writer, sheet_name=sheet_an, startrow=row) # By Type
    writer.sheets[sheet_an].write(row-1, 0, "By Type")
    row += analysis_dfs[2].shape[0] + 4
    
    analysis_dfs[3].to_excel(writer, sheet_name=sheet_an, startrow=row) # By Source
    writer.sheets[sheet_an].write(row-1, 0, "By Source")
    row += analysis_dfs[3].shape[0] + 4
    
    analysis_dfs[4].to_excel(writer, sheet_name=sheet_an, startrow=row) # By Category
    writer.sheets[sheet_an].write(row-1, 0, "By Category")
    row += analysis_dfs[4].shape[0] + 4
    
    analysis_dfs[5].to_excel(writer, sheet_name=sheet_an, startrow=row) # By Payment
    writer.sheets[sheet_an].write(row-1, 0, "By Payment")
    
    # Sheet 4: Source Data
    df.to_excel(writer, sheet_name='Source Data', index=False)
    
    # Sheet 5: Visualizations
    viz_sheet = writer.book.add_worksheet('Visualizations')
    viz_sheet.write(0, 0, "Visualizations")
    
    # Insert images
    viz_sheet.insert_image('A2', 'final_viz1.png', {'x_scale': 0.6, 'y_scale': 0.6})
    viz_sheet.insert_image('A25', 'final_viz2.png', {'x_scale': 0.6, 'y_scale': 0.6})
    viz_sheet.insert_image('A48', 'final_viz3.png', {'x_scale': 0.6, 'y_scale': 0.6})
    viz_sheet.insert_image('L2', 'final_viz4.png', {'x_scale': 0.6, 'y_scale': 0.6})
    viz_sheet.insert_image('L25', 'final_viz5.png', {'x_scale': 0.6, 'y_scale': 0.6})

    writer.close()

def main():
    # 1. Load
    df = load_and_preprocess(INPUT_FILE)
    if df is None: return

    # 2. Validate
    clean_log, val_sum = generate_validation_and_log(df)

    # 3. Analyze
    analysis_results = perform_analysis(df)

    # 4. Visualize
    generate_visualizations(df)

    # 5. Export
    save_to_excel(df, clean_log, val_sum, analysis_results, OUTPUT_FILENAME)
    print("Process Complete!")

if __name__ == "__main__":
    main()
