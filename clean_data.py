import pandas as pd
import numpy as np

# Load the raw CSV safely 
input_path = "amazon/Reviews.csv"
print(f"Loading data from: {input_path}")

df = pd.read_csv(
    input_path,
    on_bad_lines="skip",
    encoding="utf-8",
    quotechar='"',
    escapechar="\\"
)

print(f"Loaded {len(df)} rows and {len(df.columns)} columns.")

# Normalize column names
df.columns = (
    df.columns.str.strip()
              .str.replace(" ", "_")
              .str.replace("-", "_")
              .str.replace("__", "_")
)

expected_cols = [
    "Id", "ProductId", "UserId", "ProfileName",
    "HelpfulnessNumerator", "HelpfulnessDenominator",
    "Score", "Time", "Summary", "Text"
]
df = df[[col for col in expected_cols if col in df.columns]]
print("Columns after normalization:", list(df.columns))

# Drop completely empty or duplicate rows
df.dropna(how="all", inplace=True)
df.drop_duplicates(subset=["UserId", "ProductId", "Summary", "Text"], inplace=True)
print(f"Rows remaining after removing blanks/duplicates: {len(df)}")

# Clean numeric columns
num_cols = ["HelpfulnessNumerator", "HelpfulnessDenominator", "Score", "Time"]
for col in num_cols:
    df[col] = pd.to_numeric(df[col], errors="coerce")

df = df[df["Score"].between(1, 5, inclusive="both")]
df[num_cols] = df[num_cols].fillna(0).astype(int)

# Convert Unix timestamps to Year, Month, Day
if "Time" in df.columns:
    try:
        df["Time"] = pd.to_numeric(df["Time"], errors="coerce")
        df = df[(df["Time"] > 9e8) & (df["Time"] < 2e9)]  # valid timestamp range
        df["ReviewTime"] = pd.to_datetime(df["Time"], unit="s", errors="coerce", utc=True)
        df.dropna(subset=["ReviewTime"], inplace=True)

        df["Year"]  = df["ReviewTime"].dt.year.astype(int)
        df["Month"] = df["ReviewTime"].dt.month.astype(int)
        df["Day"]   = df["ReviewTime"].dt.day.astype(int)

        # Drop Time & ReviewTime (not needed for DB)
        df.drop(columns=["Time", "ReviewTime"], inplace=True)

        print("Extracted Year, Month, Day and removed Time columns.")
        print(df[["Year", "Month", "Day"]].head(3))
    except Exception as e:
        print(f"Time conversion error: {e}")

# Clean text columns 
text_fields = ["ProfileName", "Summary", "Text"]
for col in text_fields:
    if col in df.columns:
        df[col] = (
            df[col].astype(str)
            .str.replace("\n", " ", regex=False)
            .str.replace("\r", " ", regex=False)
            .str.replace('"', "'", regex=False)
            .str.strip()
        )
df = df[(df["Text"].str.len() > 5) & (df["Summary"].str.len() > 2)]

# Compute Helpfulness Ratio
df["HelpfulnessRatio"] = np.where(
    df["HelpfulnessDenominator"] > 0,
    df["HelpfulnessNumerator"] / df["HelpfulnessDenominator"],
    0
)
df.loc[df["HelpfulnessRatio"] > 1, "HelpfulnessRatio"] = 1.0

# Reorder columns
cols_order = [
    "Id", "ProductId", "UserId", "ProfileName",
    "HelpfulnessNumerator", "HelpfulnessDenominator", "HelpfulnessRatio",
    "Score", "Year", "Month", "Day", "Summary", "Text"
]
df = df[[col for col in cols_order if col in df.columns]]

# Export final cleaned dataset
output_path = "amazon/Reviews_cleaned.csv"
df.to_csv(output_path, index=False, encoding="utf-8", quoting=1)

print(f"\nCleaned data saved to: {output_path}")
print(f"Final row count: {len(df):,}")
