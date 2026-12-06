import sys
import pandas as pd
p = sys.argv[1]
xl = pd.ExcelFile(p)
print("SHEETS:", xl.sheet_names)
for s in xl.sheet_names:
    df = xl.parse(s)
    print("\n=== sheet:", s, "shape:", df.shape)
    print("cols:", list(df.columns)[:15])
    print(df.head(8).to_string()[:1500])
