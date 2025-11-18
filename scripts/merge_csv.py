#!/usr/bin/env python3
# ────────────────────────────────────────────────────────────────
# merge_csv.py — merges all elbencho CSVs in <run>/raw into one
# absolute-path merged.csv under <run>/aggregated
# ────────────────────────────────────────────────────────────────

import sys
import os
import pandas as pd

def merge_csv(raw_dir: str, agg_dir: str) -> None:
    raw_dir = os.path.abspath(raw_dir)
    agg_dir = os.path.abspath(agg_dir)
    os.makedirs(agg_dir, exist_ok=True)

    csv_files = [
        os.path.join(raw_dir, f)
        for f in os.listdir(raw_dir)
        if f.lower().endswith(".csv")
    ]

    if not csv_files:
        sys.exit(f"❌ No CSV files found in {raw_dir}")

    frames = []
    for f in sorted(csv_files):
        try:
            df = pd.read_csv(f)
            df["source_file"] = os.path.basename(f)
            frames.append(df)
        except Exception as e:
            print(f"⚠️  Skipping {f}: {e}")

    if not frames:
        sys.exit("❌ No valid CSVs to merge.")

    merged = pd.concat(frames, ignore_index=True)
    out_path = os.path.join(agg_dir, "merged.csv")
    merged.to_csv(out_path, index=False)
    print(f"✅ merged.csv written → {out_path}")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: merge_csv.py <raw_dir> <aggregated_dir>")
        sys.exit(1)
    merge_csv(sys.argv[1], sys.argv[2])
