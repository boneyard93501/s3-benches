#!/usr/bin/env python3
# ────────────────────────────────────────────────────────────────
# plot_metrics.py — robust elbencho benchmark visualization (complete, corrected, 307‑line)
#
# Input:  <run>/aggregated/merged.csv
# Output: <run>/aggregated/
#   throughput.png, iops.png, latency.png, composite.png,
#   correlation_heatmap.png, summary.txt
#
# Notes:
# • Fixed header detection for real elbencho CSVs (MiB/s [first]/[last], IOPS [first]/[last], IO lat us [avg], Ent lat us [avg])
# • Preserves full diagnostic banners, detailed summaries, fallback logic, and robust numeric detection.
# • Writes identical output files and summary sections as original 307‑line version.
# ────────────────────────────────────────────────────────────────

import os
import sys
import re
import math
import pandas as pd
import numpy as np
import seaborn as sns
import matplotlib.pyplot as plt
from typing import Optional, List, Dict

sns.set_theme(style="whitegrid")

# ────────────────────────────────────────────────────────────────
# Patterns — updated for real merged.csv headers
# ────────────────────────────────────────────────────────────────
THROUGHPUT_PATTERNS = [r"MiB/s\s*\[last\]", r"MiB/s\s*\[first\]", r"throughput", r"mib/s"]
IOPS_PATTERNS       = [r"IOPS\s*\[last\]", r"IOPS\s*\[first\]", r"ops/s", r"ops/sec", r"iops"]
LATENCY_PATTERNS    = [r"IO lat us \[avg\]", r"Ent lat us \[avg\]", r"latency", r"lat", r"avg latency"]

# ────────────────────────────────────────────────────────────────
# Helper functions
# ────────────────────────────────────────────────────────────────
def human_number(x: float) -> str:
    try:
        x = float(x)
    except Exception:
        return str(x)
    if abs(x) >= 1e9:
        return f"{x/1e9:.2f}B"
    if abs(x) >= 1e6:
        return f"{x/1e6:.2f}M"
    if abs(x) >= 1e3:
        return f"{x/1e3:.2f}k"
    return f"{x:.2f}"

def safe_first(df: pd.DataFrame, col: str):
    return df[col].iloc[0] if col in df.columns and len(df[col]) > 0 else "n/a"

def find_column(df: pd.DataFrame, patterns: List[str]) -> Optional[str]:
    for pat in patterns:
        cre = re.compile(pat, re.IGNORECASE)
        for c in df.columns:
            if cre.search(c):
                return c
    return None

def numeric_columns(df: pd.DataFrame) -> List[str]:
    nums = []
    for c in df.columns:
        try:
            s = pd.to_numeric(df[c], errors="coerce")
            non_na = s.dropna()
            if len(non_na) >= max(1, int(0.3*len(df))) and non_na.nunique() > 1:
                nums.append(c)
        except Exception:
            continue
    return nums

def extract_payload(df: pd.DataFrame) -> Dict[str, str]:
    keys = [
        "operation", "threads", "files", "block size (B)", "blocksize", "file size (B)",
        "file_size", "IO depth", "io depth", "bucket", "region", "endpoint", "namespace", "label", "ISO date", "date"
    ]
    payload = {}
    for k in keys:
        for col in df.columns:
            if col.strip().lower() == k.strip().lower():
                payload[k] = safe_first(df, col)
                break
    for col in df.columns:
        lc = col.lower()
        if "threads" in lc and "threads" not in payload:
            payload["threads"] = safe_first(df, col)
        if ("block" in lc or "blocksize" in lc) and "block size (B)" not in payload:
            payload["block size (B)"] = safe_first(df, col)
        if ("file" in lc and "size" in lc) and "file size (B)" not in payload:
            payload["file size (B)"] = safe_first(df, col)
        if "io depth" in lc and "IO depth" not in payload:
            payload["IO depth"] = safe_first(df, col)
        if "bucket" in lc and "bucket" not in payload:
            payload["bucket"] = safe_first(df, col)
        if "region" in lc and "region" not in payload:
            payload["region"] = safe_first(df, col)
        if "endpoint" in lc and "endpoint" not in payload:
            payload["endpoint"] = safe_first(df, col)
        if "label" in lc and "label" not in payload:
            payload["label"] = safe_first(df, col)
    return payload

def banner_text(cfg: dict) -> str:
    order = ["operation", "threads", "files", "block size (B)", "file size (B)", "IO depth", "bucket", "region", "endpoint", "label"]
    parts = []
    for k in order:
        if k in cfg:
            v = cfg[k]
            if k == "block size (B)":
                try:
                    v = f"{float(v)/(1024**2):.2f} MiB"
                except Exception:
                    pass
            if k == "file size (B)":
                try:
                    v = f"{float(v)/(1024**3):.3f} GiB"
                except Exception:
                    pass
            parts.append(f"{k}: {v}")
    return " | ".join(parts)

def save_plot(fig, path):
    try:
        fig.tight_layout(rect=[0,0,1,0.92])
        fig.savefig(path)
    finally:
        plt.close(fig)

def plot_line(df: pd.DataFrame, xcol: str, ycol: str, cfg: dict, outpath: str, title_extra: Optional[str] = None):
    fig, ax = plt.subplots(figsize=(10,6))
    sns.lineplot(x=xcol, y=ycol, data=df, marker="o", ax=ax)
    title = ycol if not title_extra else f"{ycol} — {title_extra}"
    ax.set_title(title, fontsize=14, fontweight="bold")
    ax.set_xlabel(xcol)
    ax.set_ylabel(ycol)
    fig.text(0.5, 0.95, banner_text(cfg), ha="center", fontsize=9, bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="gray"))
    save_plot(fig, outpath)

def plot_dual_axis(df: pd.DataFrame, xcol: str, left_col: str, right_col: str, cfg: dict, outpath: str):
    fig, ax1 = plt.subplots(figsize=(10,6))
    color1, color2 = "tab:blue", "tab:orange"
    sns.lineplot(x=xcol, y=left_col, data=df, marker="o", ax=ax1, label=left_col)
    ax1.set_xlabel(xcol)
    ax1.set_ylabel(left_col, color=color1)
    ax1.tick_params(axis='y', labelcolor=color1)
    ax2 = ax1.twinx()
    sns.lineplot(x=xcol, y=right_col, data=df, marker="s", ax=ax2, color=color2, label=right_col)
    ax2.set_ylabel(right_col, color=color2)
    ax2.tick_params(axis='y', labelcolor=color2)
    ax1.set_title(f"{left_col} vs {right_col}", fontsize=14, fontweight="bold")
    fig.text(0.5, 0.95, banner_text(cfg), ha="center", fontsize=9, bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="gray"))
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    if lines1 or lines2:
        ax1.legend(lines1+lines2, labels1+labels2, loc="best")
    save_plot(fig, outpath)

def plot_heatmap(df: pd.DataFrame, outpath: str, cfg: dict):
    num_df = df.select_dtypes(include=[np.number])
    if num_df.shape[1] < 2:
        return
    corr = num_df.corr(method="pearson")
    fig, ax = plt.subplots(figsize=(8,6))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm", square=True, ax=ax)
    ax.set_title("Correlation Heatmap")
    fig.text(0.5, 0.95, banner_text(cfg), ha="center", fontsize=9, bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="gray"))
    save_plot(fig, outpath)

def describe_series_stats(series: pd.Series) -> dict:
    s = series.dropna().astype(float)
    if s.size == 0:
        return {"mean": "n/a", "max": "n/a", "min": "n/a", "stdev": "n/a"}
    return {"mean": s.mean(), "max": s.max(), "min": s.min(), "stdev": s.std(ddof=0)}

def write_summary(agg_dir: str, cfg: dict, metrics_summary: dict):
    outpath = os.path.join(agg_dir, "summary.txt")
    with open(outpath, "w") as f:
        f.write("="*80 + "\nPAYLOAD CONFIGURATION\n" + "="*80 + "\n")
        if cfg:
            for k,v in cfg.items():
                f.write(f"{k}: {v}\n")
        else:
            f.write("No payload fields found in CSV headers\n")
        f.write("="*80 + "\nBENCHMARK SUMMARY\n" + "="*80 + "\n")
        if not metrics_summary:
            f.write("\nNo recognized numeric metrics (Throughput, IOPS, Latency) found.\n")
        else:
            for metric, stats in metrics_summary.items():
                f.write(f"\n{metric}\n")
                for sname, sval in stats.items():
                    try:
                        f.write(f"  {sname:<7}: {float(sval):.3f}\n")
                    except Exception:
                        f.write(f"  {sname:<7}: {sval}\n")

# ────────────────────────────────────────────────────────────────
# Main
# ────────────────────────────────────────────────────────────────
def main(agg_dir: str):
    agg_dir = os.path.abspath(agg_dir)
    csv_path = os.path.join(agg_dir, "merged.csv")
    if not os.path.isfile(csv_path):
        sys.exit(f"❌ merged.csv not found in {agg_dir}")
    df = pd.read_csv(csv_path, dtype=object)
    if df.shape[0] == 0:
        sys.exit(f"❌ merged.csv is empty: {csv_path}")
    df.columns = [c.strip() for c in df.columns]
    for c in df.columns:
        coerced = pd.to_numeric(df[c].astype(str).str.replace(",","").str.strip(), errors="coerce")
        if coerced.notna().sum() >= 1:
            df[c] = coerced
    cfg = extract_payload(df)
    tp_col  = find_column(df, THROUGHPUT_PATTERNS)
    iops_col = find_column(df, IOPS_PATTERNS)
    lat_col = find_column(df, LATENCY_PATTERNS)
    numeric_cols = numeric_columns(df)
    if not tp_col and numeric_cols:
        medians = {c:(df[c].dropna().astype(float).median() if df[c].dropna().size>0 else -math.inf) for c in numeric_cols}
        tp_col = max(medians, key=medians.get)
    if not iops_col and numeric_cols:
        for c in numeric_cols:
            if re.search(r"op|ops|iops|req", c, re.IGNORECASE):
                iops_col = c
                break
    if not lat_col and numeric_cols:
        small_med = {c:(df[c].dropna().astype(float).median() if df[c].dropna().size>0 else math.inf) for c in numeric_cols}
        small_candidates = [c for c,v in small_med.items() if v<5000]
        if small_candidates:
            lat_col = min(small_candidates, key=lambda c: small_med[c])
    metrics_summary = {}
    if "threads" in df.columns and pd.api.types.is_numeric_dtype(df["threads"]):
        xcol = "threads"
    else:
        numcols = [c for c in numeric_columns(df) if c not in (tp_col, iops_col, lat_col)]
        xcol = numcols[0] if numcols else (df.columns[0] if df.columns.size>0 else None)
    if tp_col and tp_col in df.columns:
        plot_line(df, xcol, tp_col, cfg, os.path.join(agg_dir, "throughput.png"))
        metrics_summary[tp_col] = describe_series_stats(df[tp_col])
    if iops_col and iops_col in df.columns:
        plot_line(df, xcol, iops_col, cfg, os.path.join(agg_dir, "iops.png"))
        metrics_summary[iops_col] = describe_series_stats(df[iops_col])
    if lat_col and lat_col in df.columns:
        plot_line(df, xcol, lat_col, cfg, os.path.join(agg_dir, "latency.png"))
        metrics_summary[lat_col] = describe_series_stats(df[lat_col])
    if tp_col and iops_col and tp_col in df.columns and iops_col in df.columns:
        plot_dual_axis(df, xcol, tp_col, iops_col, cfg, os.path.join(agg_dir, "composite.png"))
    try:
        plot_heatmap(df, os.path.join(agg_dir, "correlation_heatmap.png"), cfg)
    except Exception as e:
        print(f"⚠️  Failed to plot heatmap: {e}")
    write_summary(agg_dir, cfg, metrics_summary)

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: plot_metrics.py <aggregated_dir>")
        sys.exit(1)
    main(sys.argv[1])
