#!/usr/bin/env python3
"""
Baseline Tracking System for S3 Benchmark Results
Maintains historical performance database and detects regressions
"""

import os
import sys
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

sns.set_theme(style="whitegrid")


class BaselineTracker:
    """Track and analyze benchmark performance over time"""
    
    def __init__(self, results_base: Path):
        self.results_base = Path(results_base).resolve()
        self.baseline_db = self.results_base / 'baseline.json'
        self.trends_dir = self.results_base / 'trends'
        self.trends_dir.mkdir(exist_ok=True)
        
        self.db = self._load_database()
    
    def _load_database(self) -> Dict:
        """Load or initialize baseline database"""
        if self.baseline_db.exists():
            with open(self.baseline_db, 'r') as f:
                return json.load(f)
        return {
            'runs': [],
            'metadata': {
                'created': datetime.now().isoformat(),
                'last_updated': datetime.now().isoformat()
            }
        }
    
    def _save_database(self):
        """Persist baseline database"""
        self.db['metadata']['last_updated'] = datetime.now().isoformat()
        with open(self.baseline_db, 'w') as f:
            json.dump(self.db, f, indent=2)
    
    def ingest_run(self, run_dir: Path, run_tag: str):
        """Ingest a new benchmark run into baseline database"""
        merged_csv = run_dir / 'aggregated' / 'merged.csv'
        if not merged_csv.exists():
            print(f"⚠️  No merged.csv found in {run_dir}")
            return
        
        df = pd.read_csv(merged_csv)
        
        # Extract summary statistics
        run_summary = {
            'tag': run_tag,
            'timestamp': datetime.now().isoformat(),
            'run_dir': str(run_dir),
            'providers': {},
            'overall': {}
        }
        
        # Find metric columns
        throughput_col = self._find_column(df, [r'MiB/s\s*\[last\]', r'throughput'])
        iops_col = self._find_column(df, [r'IOPS\s*\[last\]', r'ops/s'])
        latency_col = self._find_column(df, [r'IO lat us \[avg\]', r'latency'])
        
        # Overall statistics
        if throughput_col and throughput_col in df.columns:
            run_summary['overall']['throughput'] = {
                'mean': float(df[throughput_col].mean()),
                'std': float(df[throughput_col].std()),
                'min': float(df[throughput_col].min()),
                'max': float(df[throughput_col].max()),
                'p50': float(df[throughput_col].median()),
                'p95': float(df[throughput_col].quantile(0.95))
            }
        
        if iops_col and iops_col in df.columns:
            run_summary['overall']['iops'] = {
                'mean': float(df[iops_col].mean()),
                'std': float(df[iops_col].std()),
                'min': float(df[iops_col].min()),
                'max': float(df[iops_col].max())
            }
        
        if latency_col and latency_col in df.columns:
            run_summary['overall']['latency'] = {
                'mean': float(df[latency_col].mean()),
                'std': float(df[latency_col].std()),
                'p50': float(df[latency_col].median()),
                'p95': float(df[latency_col].quantile(0.95)),
                'p99': float(df[latency_col].quantile(0.99))
            }
        
        # Per-provider statistics
        if 'provider' in df.columns:
            for provider in df['provider'].unique():
                prov_data = df[df['provider'] == provider]
                run_summary['providers'][provider] = {}
                
                if throughput_col and throughput_col in prov_data.columns:
                    run_summary['providers'][provider]['throughput'] = {
                        'mean': float(prov_data[throughput_col].mean()),
                        'std': float(prov_data[throughput_col].std())
                    }
                
                if latency_col and latency_col in prov_data.columns:
                    run_summary['providers'][provider]['latency'] = {
                        'mean': float(prov_data[latency_col].mean()),
                        'p95': float(prov_data[latency_col].quantile(0.95))
                    }
        
        self.db['runs'].append(run_summary)
        self._save_database()
        
        print(f"✅ Ingested run: {run_tag}")
    
    def _find_column(self, df: pd.DataFrame, patterns: List[str]) -> Optional[str]:
        """Find column matching patterns"""
        import re
        for pat in patterns:
            for col in df.columns:
                if re.search(pat, col, re.IGNORECASE):
                    return col
        return None
    
    def detect_regressions(self, threshold: float = 0.1) -> List[Dict]:
        """Detect performance regressions compared to baseline"""
        if len(self.db['runs']) < 2:
            print("⚠️  Need at least 2 runs to detect regressions")
            return []
        
        baseline = self.db['runs'][0]
        latest = self.db['runs'][-1]
        
        regressions = []
        
        # Check overall throughput
        if 'throughput' in baseline.get('overall', {}) and 'throughput' in latest.get('overall', {}):
            baseline_tp = baseline['overall']['throughput']['mean']
            latest_tp = latest['overall']['throughput']['mean']
            change = (latest_tp - baseline_tp) / baseline_tp
            
            if change < -threshold:
                regressions.append({
                    'metric': 'Overall Throughput',
                    'baseline': baseline_tp,
                    'latest': latest_tp,
                    'change_pct': change * 100,
                    'severity': 'HIGH' if change < -0.2 else 'MEDIUM'
                })
        
        # Check per-provider
        for provider in baseline.get('providers', {}).keys():
            if provider not in latest.get('providers', {}):
                continue
            
            if 'throughput' in baseline['providers'][provider] and \
               'throughput' in latest['providers'][provider]:
                baseline_tp = baseline['providers'][provider]['throughput']['mean']
                latest_tp = latest['providers'][provider]['throughput']['mean']
                change = (latest_tp - baseline_tp) / baseline_tp
                
                if change < -threshold:
                    regressions.append({
                        'metric': f'{provider} Throughput',
                        'baseline': baseline_tp,
                        'latest': latest_tp,
                        'change_pct': change * 100,
                        'severity': 'HIGH' if change < -0.2 else 'MEDIUM'
                    })
        
        return regressions
    
    def plot_historical_trends(self):
        """Generate historical trend visualizations"""
        if len(self.db['runs']) < 2:
            print("⚠️  Need at least 2 runs for trend analysis")
            return
        
        # Prepare data
        runs = []
        for run in self.db['runs']:
            run_data = {'tag': run['tag'], 'timestamp': run['timestamp']}
            
            if 'throughput' in run.get('overall', {}):
                run_data['throughput'] = run['overall']['throughput']['mean']
            if 'latency' in run.get('overall', {}):
                run_data['latency'] = run['overall']['latency']['mean']
            if 'iops' in run.get('overall', {}):
                run_data['iops'] = run['overall']['iops']['mean']
            
            runs.append(run_data)
        
        df = pd.DataFrame(runs)
        df['run_number'] = range(1, len(df) + 1)
        
        # Plot trends
        fig, axes = plt.subplots(2, 2, figsize=(16, 10))
        
        # Throughput over time
        if 'throughput' in df.columns:
            axes[0, 0].plot(df['run_number'], df['throughput'], 'o-', linewidth=2, markersize=8)
            axes[0, 0].set_xlabel('Run Number')
            axes[0, 0].set_ylabel('Throughput (MiB/s)')
            axes[0, 0].set_title('Throughput Trend', fontsize=12, fontweight='bold')
            axes[0, 0].grid(alpha=0.3)
            
            # Add baseline line
            baseline_tp = df['throughput'].iloc[0]
            axes[0, 0].axhline(y=baseline_tp, color='r', linestyle='--', 
                              alpha=0.5, label=f'Baseline: {baseline_tp:.1f}')
            axes[0, 0].legend()
        
        # Latency over time
        if 'latency' in df.columns:
            axes[0, 1].plot(df['run_number'], df['latency'], 'o-', 
                           linewidth=2, markersize=8, color='orange')
            axes[0, 1].set_xlabel('Run Number')
            axes[0, 1].set_ylabel('Latency (μs)')
            axes[0, 1].set_title('Latency Trend', fontsize=12, fontweight='bold')
            axes[0, 1].grid(alpha=0.3)
            
            baseline_lat = df['latency'].iloc[0]
            axes[0, 1].axhline(y=baseline_lat, color='r', linestyle='--', 
                              alpha=0.5, label=f'Baseline: {baseline_lat:.0f}')
            axes[0, 1].legend()
        
        # Relative performance (% of baseline)
        if 'throughput' in df.columns:
            baseline = df['throughput'].iloc[0]
            relative_perf = (df['throughput'] / baseline) * 100
            
            colors = ['green' if x >= 100 else 'red' for x in relative_perf]
            axes[1, 0].bar(df['run_number'], relative_perf, color=colors, alpha=0.7)
            axes[1, 0].axhline(y=100, color='black', linestyle='--', linewidth=2)
            axes[1, 0].set_xlabel('Run Number')
            axes[1, 0].set_ylabel('Performance (% of baseline)')
            axes[1, 0].set_title('Relative Performance', fontsize=12, fontweight='bold')
            axes[1, 0].grid(axis='y', alpha=0.3)
        
        # Run-to-run change
        if 'throughput' in df.columns and len(df) > 1:
            changes = df['throughput'].pct_change() * 100
            colors = ['green' if x >= 0 else 'red' for x in changes[1:]]
            
            axes[1, 1].bar(df['run_number'][1:], changes[1:], color=colors, alpha=0.7)
            axes[1, 1].axhline(y=0, color='black', linestyle='-', linewidth=1)
            axes[1, 1].set_xlabel('Run Number')
            axes[1, 1].set_ylabel('Change from Previous (%)')
            axes[1, 1].set_title('Run-to-Run Performance Change', fontsize=12, fontweight='bold')
            axes[1, 1].grid(axis='y', alpha=0.3)
        
        plt.suptitle('Historical Performance Trends', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(self.trends_dir / 'historical_trends.png', dpi=150, bbox_inches='tight')
        plt.close()
        
        print(f"📈 Historical trends saved to: {self.trends_dir / 'historical_trends.png'}")
    
    def generate_regression_report(self):
        """Generate regression detection report"""
        regressions = self.detect_regressions()
        
        report_path = self.trends_dir / 'regression_report.txt'
        with open(report_path, 'w') as f:
            f.write("=" * 80 + "\n")
            f.write("PERFORMANCE REGRESSION ANALYSIS\n")
            f.write("=" * 80 + "\n\n")
            
            if not regressions:
                f.write("✅ No significant regressions detected!\n")
            else:
                f.write(f"⚠️  {len(regressions)} regression(s) detected:\n\n")
                
                for reg in regressions:
                    f.write(f"Metric: {reg['metric']}\n")
                    f.write(f"  Baseline: {reg['baseline']:.2f}\n")
                    f.write(f"  Latest: {reg['latest']:.2f}\n")
                    f.write(f"  Change: {reg['change_pct']:.1f}%\n")
                    f.write(f"  Severity: {reg['severity']}\n\n")
            
            f.write("\n" + "=" * 80 + "\n")
            f.write("RUN HISTORY\n")
            f.write("=" * 80 + "\n\n")
            
            for idx, run in enumerate(self.db['runs'], 1):
                f.write(f"Run {idx}: {run['tag']}\n")
                f.write(f"  Timestamp: {run['timestamp']}\n")
                if 'throughput' in run.get('overall', {}):
                    f.write(f"  Throughput: {run['overall']['throughput']['mean']:.1f} MiB/s\n")
                if 'latency' in run.get('overall', {}):
                    f.write(f"  Latency: {run['overall']['latency']['mean']:.0f} μs\n")
                f.write("\n")
        
        print(f"📄 Regression report: {report_path}")
        return regressions


def main():
    if len(sys.argv) < 3:
        print("Usage: baseline_tracker.py <command> <results_base> [run_dir] [run_tag]")
        print("\nCommands:")
        print("  ingest <results_base> <run_dir> <run_tag>  - Add run to baseline")
        print("  analyze <results_base>                      - Analyze trends and regressions")
        print("  report <results_base>                       - Generate reports")
        sys.exit(1)
    
    command = sys.argv[1]
    results_base = Path(sys.argv[2])
    
    tracker = BaselineTracker(results_base)
    
    if command == 'ingest':
        if len(sys.argv) != 5:
            print("Usage: baseline_tracker.py ingest <results_base> <run_dir> <run_tag>")
            sys.exit(1)
        
        run_dir = Path(sys.argv[3])
        run_tag = sys.argv[4]
        tracker.ingest_run(run_dir, run_tag)
        
    elif command == 'analyze':
        tracker.plot_historical_trends()
        regressions = tracker.detect_regressions()
        
        if regressions:
            print(f"\n⚠️  {len(regressions)} regression(s) detected:")
            for reg in regressions:
                print(f"  - {reg['metric']}: {reg['change_pct']:.1f}% ({reg['severity']})")
        else:
            print("\n✅ No regressions detected")
    
    elif command == 'report':
        tracker.generate_regression_report()
        tracker.plot_historical_trends()
    
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)


if __name__ == '__main__':
    main()
