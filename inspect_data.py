import pandas as pd

try:
    df = pd.read_csv('urbanthreads_q4.csv')
    print("Columns:", df.columns.tolist())
    print("\nHead:\n", df.head())
    
    print("\nUnique Types:", df['Type'].unique())
    print("\nUnique Statuses:", df['Status'].unique())
    print("\nUnique Payments:", df['Payment'].unique())
    
    # Check date columns format sample
    print("\nDate samples:")
    print("Order Date:", df['Order Date'].head())
    print("Del Date:", df['Del Date'].head())
    print("Ret Rec:", df['Ret Rec'].head())

except Exception as e:
    print(f"Error loading or inspecting data: {e}")
