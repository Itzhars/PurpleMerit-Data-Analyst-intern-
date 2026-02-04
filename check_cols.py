import pandas as pd

df = pd.read_csv('urbanthreads_preprocessed.csv')
print(df.columns.tolist())
print(df.head(2))
