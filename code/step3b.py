import sys, pandas as pd, numpy as np
meta = pd.read_parquet(sys.argv[1])
lin  = pd.read_csv(sys.argv[2])
print("meta shape:", meta.shape)
print("columns:", list(meta.columns))
print()
print(meta['source_dataset'].value_counts().to_string())
