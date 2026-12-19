import pandas as pd

for path in ['data/IPL_01.xlsx', 'data/lp_2026.xlsx', 'data/lp_cvm_1992_2026.xlsx']:
    print(path)
    xls = pd.ExcelFile(path)
    print("Sheets:", xls.sheet_names)
    for sheet in xls.sheet_names:
        df = pd.read_excel(path, sheet_name=sheet)
        print(f"  Sheet '{sheet}': shape {df.shape}")
        # print first 3 columns and first 5 rows non-empty
        print(df.dropna(how='all').head(3).to_string())
