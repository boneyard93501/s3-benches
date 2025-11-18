#!/usr/bin/env python3
"""
Multi-Provider S3 Benchmark Comparison
Head-to-head performance analysis with cost-effectiveness metrics
"""

import sys
from pathlib import Path
from typing import Dict, List, Optional
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats

sns.set_theme(style="whitegrid")


class ProviderComparator:
    """Compare S3 providers across multiple dimensions"""
    
    # Approximate pricing ($/GB/month for storage, $/GB for egress)
    PROVIDER_COSTS = {
        'ic-eu': {'storage': 0.004, 'egress': 0.01, 'name': 'Impossible Cloud'},
        'aws-us-east-1': {'storage': 0.023, 'egress': 0.09, 'name': 'AWS S3'},
        'backblaze-us-west': {'storage': 0.005, 'egress': 0.01, 'name': 'Backblaze B2'},
        'wasabi-us-central': {'storage': 0.0059, 'egress': 0.00, 'name': 'Wasabi'}
    }
    
    def __init__(self, agg_dir: Path):
        self.agg_dir = Path(agg_dir).resolve()
        self.compare_dir = self.agg_dir.parent / 'comparison'
        self.compare_dir.mkdir(exist_ok=True)
        
        csv_path = self.agg_dir / 'merged.csv'
        if not csv_path.exists():
            raise FileNotFoundError(f"merged.csv not found: {csv_path}")
        
        self.df = pd.read_csv(csv_path)
        self._prepare_data()
    
    def _prepare_data(self):
        """Clean and prepare data for comparison"""
        # Strip column names
        self.df.columns = self.df.columns.str.strip()
        
        # Extract provider from source_file if available
        if 'source_file' in self.df.columns and 'provider' not in self.df.columns:
            self.df['provider'] = self.df['source_file'].str.extract(r'bench-([^-]+)-')[0]
        
        # Identify metric columns
        import re
        self.throughput_col = self._find_column([r'MiB/s\s*\[last\]', r'throughput'])
        self.iops_col = self._find_column([r'IOPS\s*\[last\]', r'ops/s'])
        self.latency_col = self._find_column([r'IO lat us \[avg\]', r'latency'])
    
    def _find_column(self, patterns: List[str]) -> Optional[str]:
        """Find column matching patterns"""
        import re
        for pat in patterns:
            for col in self.df.columns:
                if re.search(pat, col, re.IGNORECASE):
                    return col
        return None
    
    def generate_all_comparisons(self):
        """Generate comprehensive provider comparison suite"""
        print("🔍 Generating multi-provider comparisons...")
        
        if 'provider' not in self.df.columns:
            print("⚠️  No provider information found in data")
            return
        
        providers = self.df['provider'].unique()
        if len(providers) < 2:
            print(f"⚠️  Only {len(providers)} provider(s) found. Need at least 2 for comparison.")
            return
        
        self.plot_head_to_head()
        self.plot_cost_effectiveness()
        self.plot_performance_profiles()
        self.plot_workload_suitability()
        self.generate_comparison_report()
        
        print(f"✅ Comparisons saved to: {self.compare_dir}")
    
    def plot_head_to_head(self):
        """Direct head-to-head provider comparison"""
        fig, axes = plt.subplots(2, 2, figsize=(16, 12))
        
        providers = sorted(self.df['provider'].unique())
        
        # Throughput comparison
        if self.throughput_col and self.throughput_col in self.df.columns:
            tp_data = []
            for prov in providers:
                prov_data = self.df[self.df['provider'] == prov][self.throughput_col].dropna()
                tp_data.append(prov_data)
            
            bp = axes[0, 0].boxplot(tp_data, labels=providers, patch_artist=True)
            for patch, color in zip(bp['boxes'], sns.color_palette("husl", len(providers))):
                patch.set_facecolor(color)
            
            axes[0, 0].set_ylabel('Throughput (MiB/s)', fontsize=11, fontweight='bold')
            axes[0, 0].set_title('Throughput Distribution by Provider', fontsize=12, fontweight='bold')
            axes[0, 0].grid(axis='y', alpha=0.3)
            axes[0, 0].tick_params(axis='x', rotation=45)
        
        # IOPS comparison
        if self.iops_col and self.iops_col in self.df.columns:
            iops_data = []
            for prov in providers:
                prov_data = self.df[self.df['provider'] == prov][self.iops_col].dropna()
                iops_data.append(prov_data)
            
            bp = axes[0, 1].boxplot(iops_data, labels=providers, patch_artist=True)
            for patch, color in zip(bp['boxes'], sns.color_palette("husl", len(providers))):
                patch.set_facecolor(color)
            
            axes[0, 1].set_ylabel('IOPS', fontsize=11, fontweight='bold')
            axes[0, 1].set_title('IOPS Distribution by Provider', fontsize=12, fontweight='bold')
            axes[0, 1].grid(axis='y', alpha=0.3)
            axes[0, 1].tick_params(axis='x', rotation=45)
        
        # Latency comparison
        if self.latency_col and self.latency_col in self.df.columns:
            lat_data = []
            for prov in providers:
                prov_data = self.df[self.df['provider'] == prov][self.latency_col].dropna()
                lat_data.append(prov_data)
            
            bp = axes[1, 0].boxplot(lat_data, labels=providers, patch_artist=True)
            for patch, color in zip(bp['boxes'], sns.color_palette("husl", len(providers))):
                patch.set_facecolor(color)
            
            axes[1, 0].set_ylabel('Latency (μs)', fontsize=11, fontweight='bold')
            axes[1, 0].set_title('Latency Distribution by Provider', fontsize=12, fontweight='bold')
            axes[1, 0].grid(axis='y', alpha=0.3)
            axes[1, 0].tick_params(axis='x', rotation=45)
        
        # Overall performance score (normalized)
        if self.throughput_col and self.latency_col:
            scores = []
            for prov in providers:
                prov_df = self.df[self.df['provider'] == prov]
                
                tp_norm = prov_df[self.throughput_col].mean() / self.df[self.throughput_col].max()
                lat_norm = self.df[self.latency_col].min() / prov_df[self.latency_col].mean()
                
                score = (tp_norm * 0.6 + lat_norm * 0.4) * 100
                scores.append(score)
            
            colors = ['green' if s == max(scores) else 'steelblue' for s in scores]
            bars = axes[1, 1].bar(range(len(providers)), scores, color=colors, alpha=0.7)
            axes[1, 1].set_xticks(range(len(providers)))
            axes[1, 1].set_xticklabels(providers, rotation=45, ha='right')
            axes[1, 1].set_ylabel('Composite Score (0-100)', fontsize=11, fontweight='bold')
            axes[1, 1].set_title('Overall Performance Score', fontsize=12, fontweight='bold')
            axes[1, 1].grid(axis='y', alpha=0.3)
            
            # Add value labels
            for bar, score in zip(bars, scores):
                height = bar.get_height()
                axes[1, 1].text(bar.get_x() + bar.get_width()/2., height,
                               f'{score:.1f}', ha='center', va='bottom', fontsize=10, fontweight='bold')
        
        plt.suptitle('Head-to-Head Provider Comparison', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(self.compare_dir / 'head_to_head.png', dpi=150, bbox_inches='tight')
        plt.close()
    
    def plot_cost_effectiveness(self):
        """Cost-performance analysis"""
        if not self.throughput_col or self.throughput_col not in self.df.columns:
            return
        
        fig, axes = plt.subplots(1, 2, figsize=(16, 6))
        
        providers = sorted(self.df['provider'].unique())
        
        # Performance per dollar (storage)
        perf_per_dollar = []
        cost_labels = []
        for prov in providers:
            avg_tp = self.df[self.df['provider'] == prov][self.throughput_col].mean()
            
            if prov in self.PROVIDER_COSTS:
                storage_cost = self.PROVIDER_COSTS[prov]['storage']
                ppd = avg_tp / storage_cost if storage_cost > 0 else 0
                perf_per_dollar.append(ppd)
                cost_labels.append(f"{self.PROVIDER_COSTS[prov]['name']}\n(${storage_cost:.4f}/GB)")
            else:
                perf_per_dollar.append(0)
                cost_labels.append(prov)
        
        bars = axes[0].bar(range(len(providers)), perf_per_dollar, alpha=0.7)
        axes[0].set_xticks(range(len(providers)))
        axes[0].set_xticklabels(cost_labels, rotation=45, ha='right', fontsize=9)
        axes[0].set_ylabel('Throughput per $ (MiB/s per $/GB/mo)', fontsize=10, fontweight='bold')
        axes[0].set_title('Cost-Effectiveness: Storage Price', fontsize=12, fontweight='bold')
        axes[0].grid(axis='y', alpha=0.3)
        
        # Color best value
        max_idx = perf_per_dollar.index(max(perf_per_dollar))
        bars[max_idx].set_color('green')
        bars[max_idx].set_alpha(0.8)
        
        # TCO comparison (assuming 1TB storage, 100GB egress/month)
        storage_tb = 1000  # GB
        egress_gb = 100
        
        tco_monthly = []
        tco_labels = []
        for prov in providers:
            if prov in self.PROVIDER_COSTS:
                storage_cost = self.PROVIDER_COSTS[prov]['storage'] * storage_tb
                egress_cost = self.PROVIDER_COSTS[prov]['egress'] * egress_gb
                total = storage_cost + egress_cost
                tco_monthly.append(total)
                tco_labels.append(self.PROVIDER_COSTS[prov]['name'])
            else:
                tco_monthly.append(0)
                tco_labels.append(prov)
        
        bars = axes[1].barh(range(len(providers)), tco_monthly, alpha=0.7)
        axes[1].set_yticks(range(len(providers)))
        axes[1].set_yticklabels(tco_labels, fontsize=9)
        axes[1].set_xlabel('Monthly Cost ($)', fontsize=10, fontweight='bold')
        axes[1].set_title(f'TCO Comparison\n({storage_tb}GB storage + {egress_gb}GB egress/mo)', 
                         fontsize=12, fontweight='bold')
        axes[1].grid(axis='x', alpha=0.3)
        
        # Color cheapest
        if tco_monthly:
            min_idx = tco_monthly.index(min([x for x in tco_monthly if x > 0]))
            bars[min_idx].set_color('green')
            bars[min_idx].set_alpha(0.8)
        
        # Add value labels
        for bar, cost in zip(bars, tco_monthly):
            width = bar.get_width()
            axes[1].text(width, bar.get_y() + bar.get_height()/2.,
                        f'${cost:.2f}', ha='left', va='center', fontsize=9, fontweight='bold')
        
        plt.suptitle('Cost-Effectiveness Analysis', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(self.compare_dir / 'cost_effectiveness.png', dpi=150, bbox_inches='tight')
        plt.close()
    
    def plot_performance_profiles(self):
        """Spider/radar chart of performance characteristics"""
        if not all([self.throughput_col, self.iops_col, self.latency_col]):
            return
        
        providers = sorted(self.df['provider'].unique())
        
        # Prepare normalized metrics
        metrics = {
            'Throughput': [],
            'IOPS': [],
            'Low Latency': [],
            'Consistency': [],
            'Scalability': []
        }
        
        for prov in providers:
            prov_df = self.df[self.df['provider'] == prov]
            
            # Throughput (normalized to max)
            tp_norm = prov_df[self.throughput_col].mean() / self.df[self.throughput_col].max()
            metrics['Throughput'].append(tp_norm * 100)
            
            # IOPS (normalized)
            if self.iops_col in prov_df.columns:
                iops_norm = prov_df[self.iops_col].mean() / self.df[self.iops_col].max()
                metrics['IOPS'].append(iops_norm * 100)
            else:
                metrics['IOPS'].append(0)
            
            # Low latency (inverse normalized)
            lat_norm = self.df[self.latency_col].min() / prov_df[self.latency_col].mean()
            metrics['Low Latency'].append(lat_norm * 100)
            
            # Consistency (inverse of CV)
            cv = prov_df[self.throughput_col].std() / prov_df[self.throughput_col].mean()
            consistency = (1 - min(cv, 1)) * 100
            metrics['Consistency'].append(consistency)
            
            # Scalability (if threads data available)
            if 'threads' in prov_df.columns:
                thread_groups = prov_df.groupby('threads')[self.throughput_col].mean()
                if len(thread_groups) > 1:
                    scaling_eff = (thread_groups.iloc[-1] / thread_groups.iloc[0]) / \
                                 (thread_groups.index[-1] / thread_groups.index[0])
                    metrics['Scalability'].append(min(scaling_eff * 100, 100))
                else:
                    metrics['Scalability'].append(50)
            else:
                metrics['Scalability'].append(50)
        
        # Create radar chart
        categories = list(metrics.keys())
        N = len(categories)
        
        angles = np.linspace(0, 2 * np.pi, N, endpoint=False).tolist()
        angles += angles[:1]
        
        fig, ax = plt.subplots(figsize=(10, 10), subplot_kw=dict(projection='polar'))
        
        for idx, prov in enumerate(providers):
            values = [metrics[cat][idx] for cat in categories]
            values += values[:1]
            
            ax.plot(angles, values, 'o-', linewidth=2, label=prov, 
                   color=sns.color_palette("husl", len(providers))[idx])
            ax.fill(angles, values, alpha=0.15, 
                   color=sns.color_palette("husl", len(providers))[idx])
        
        ax.set_xticks(angles[:-1])
        ax.set_xticklabels(categories, fontsize=11)
        ax.set_ylim(0, 100)
        ax.set_yticks([20, 40, 60, 80, 100])
        ax.set_yticklabels(['20%', '40%', '60%', '80%', '100%'], fontsize=9)
        ax.grid(True)
        
        plt.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1), fontsize=10)
        plt.title('Provider Performance Profiles\n(0-100% normalized)', 
                 fontsize=14, fontweight='bold', pad=20)
        
        plt.tight_layout()
        plt.savefig(self.compare_dir / 'performance_profiles.png', dpi=150, bbox_inches='tight')
        plt.close()
    
    def plot_workload_suitability(self):
        """Recommend providers for different workload types"""
        fig, ax = plt.subplots(figsize=(14, 8))
        
        providers = sorted(self.df['provider'].unique())
        workloads = ['Large Files', 'Small Files', 'High Throughput', 'Low Latency', 'Cost-Sensitive']
        
        # Score matrix
        scores = []
        for prov in providers:
            prov_df = self.df[self.df['provider'] == prov]
            prov_scores = []
            
            # Large files (high throughput, moderate latency ok)
            large_file_score = prov_df[self.throughput_col].mean() / self.df[self.throughput_col].max() * 100
            prov_scores.append(large_file_score)
            
            # Small files (high IOPS, low latency critical)
            if self.iops_col in prov_df.columns and self.latency_col in prov_df.columns:
                iops_score = prov_df[self.iops_col].mean() / self.df[self.iops_col].max()
                lat_score = self.df[self.latency_col].min() / prov_df[self.latency_col].mean()
                small_file_score = (iops_score * 0.6 + lat_score * 0.4) * 100
            else:
                small_file_score = 50
            prov_scores.append(small_file_score)
            
            # High throughput (max bandwidth)
            high_tp_score = prov_df[self.throughput_col].max() / self.df[self.throughput_col].max() * 100
            prov_scores.append(high_tp_score)
            
            # Low latency (minimum latency)
            if self.latency_col in prov_df.columns:
                low_lat_score = self.df[self.latency_col].min() / prov_df[self.latency_col].min() * 100
            else:
                low_lat_score = 50
            prov_scores.append(low_lat_score)
            
            # Cost-sensitive (performance per dollar)
            if prov in self.PROVIDER_COSTS:
                ppd = prov_df[self.throughput_col].mean() / self.PROVIDER_COSTS[prov]['storage']
                max_ppd = max([self.df[self.df['provider'] == p][self.throughput_col].mean() / 
                              self.PROVIDER_COSTS[p]['storage'] 
                              for p in providers if p in self.PROVIDER_COSTS])
                cost_score = (ppd / max_ppd) * 100
            else:
                cost_score = 50
            prov_scores.append(cost_score)
            
            scores.append(prov_scores)
        
        scores_array = np.array(scores)
        
        # Heatmap
        sns.heatmap(scores_array, annot=True, fmt='.0f', cmap='RdYlGn', vmin=0, vmax=100,
                   xticklabels=workloads, yticklabels=providers, ax=ax, cbar_kws={'label': 'Suitability Score'})
        
        ax.set_title('Workload Suitability Matrix\n(0-100 score)', fontsize=14, fontweight='bold')
        ax.set_xlabel('Workload Type', fontsize=11, fontweight='bold')
        ax.set_ylabel('Provider', fontsize=11, fontweight='bold')
        
        plt.tight_layout()
        plt.savefig(self.compare_dir / 'workload_suitability.png', dpi=150, bbox_inches='tight')
        plt.close()
    
    def generate_comparison_report(self):
        """Generate detailed text comparison report"""
        report_path = self.compare_dir / 'comparison_report.txt'
        
        providers = sorted(self.df['provider'].unique())
        
        with open(report_path, 'w') as f:
            f.write("=" * 80 + "\n")
            f.write("MULTI-PROVIDER S3 BENCHMARK COMPARISON REPORT\n")
            f.write("=" * 80 + "\n\n")
            
            f.write(f"Providers analyzed: {', '.join(providers)}\n")
            f.write(f"Total records: {len(self.df)}\n\n")
            
            # Performance summary
            f.write("PERFORMANCE SUMMARY\n")
            f.write("-" * 80 + "\n")
            
            for prov in providers:
                prov_df = self.df[self.df['provider'] == prov]
                f.write(f"\n{prov}:\n")
                
                if self.throughput_col in prov_df.columns:
                    tp_stats = prov_df[self.throughput_col].describe()
                    f.write(f"  Throughput: {tp_stats['mean']:.1f} ± {tp_stats['std']:.1f} MiB/s "
                           f"(range: {tp_stats['min']:.1f}-{tp_stats['max']:.1f})\n")
                
                if self.latency_col in prov_df.columns:
                    lat_stats = prov_df[self.latency_col].describe()
                    f.write(f"  Latency: {lat_stats['mean']:.0f} ± {lat_stats['std']:.0f} μs "
                           f"(p50: {lat_stats['50%']:.0f}, p95: {prov_df[self.latency_col].quantile(0.95):.0f})\n")
            
            # Rankings
            f.write("\n" + "=" * 80 + "\n")
            f.write("PERFORMANCE RANKINGS\n")
            f.write("=" * 80 + "\n\n")
            
            # Throughput ranking
            if self.throughput_col:
                tp_ranking = self.df.groupby('provider')[self.throughput_col].mean().sort_values(ascending=False)
                f.write("Throughput (highest to lowest):\n")
                for idx, (prov, tp) in enumerate(tp_ranking.items(), 1):
                    medal = ['🥇', '🥈', '🥉'][idx-1] if idx <= 3 else '  '
                    f.write(f"  {medal} {idx}. {prov}: {tp:.1f} MiB/s\n")
                f.write("\n")
            
            # Latency ranking
            if self.latency_col:
                lat_ranking = self.df.groupby('provider')[self.latency_col].mean().sort_values()
                f.write("Latency (lowest to highest):\n")
                for idx, (prov, lat) in enumerate(lat_ranking.items(), 1):
                    medal = ['🥇', '🥈', '🥉'][idx-1] if idx <= 3 else '  '
                    f.write(f"  {medal} {idx}. {prov}: {lat:.0f} μs\n")
                f.write("\n")
            
            # Cost analysis
            f.write("=" * 80 + "\n")
            f.write("COST ANALYSIS\n")
            f.write("=" * 80 + "\n\n")
            
            for prov in providers:
                if prov in self.PROVIDER_COSTS:
                    costs = self.PROVIDER_COSTS[prov]
                    f.write(f"{costs['name']} ({prov}):\n")
                    f.write(f"  Storage: ${costs['storage']:.4f}/GB/month\n")
                    f.write(f"  Egress: ${costs['egress']:.4f}/GB\n")
                    
                    # Performance per dollar
                    avg_tp = self.df[self.df['provider'] == prov][self.throughput_col].mean()
                    ppd = avg_tp / costs['storage']
                    f.write(f"  Performance/Price: {ppd:.1f} MiB/s per $/GB/mo\n\n")
            
            # Recommendations
            f.write("=" * 80 + "\n")
            f.write("RECOMMENDATIONS\n")
            f.write("=" * 80 + "\n\n")
            
            if self.throughput_col:
                best_perf = tp_ranking.index[0]
                f.write(f"Best overall performance: {best_perf}\n")
            
            if self.latency_col:
                best_latency = lat_ranking.index[0]
                f.write(f"Lowest latency: {best_latency}\n")
            
            # Best value
            if self.throughput_col:
                value_scores = {}
                for prov in providers:
                    if prov in self.PROVIDER_COSTS:
                        avg_tp = self.df[self.df['provider'] == prov][self.throughput_col].mean()
                        value_scores[prov] = avg_tp / self.PROVIDER_COSTS[prov]['storage']
                
                if value_scores:
                    best_value = max(value_scores, key=value_scores.get)
                    f.write(f"Best value (performance/price): {best_value}\n")
            
            f.write("\n" + "=" * 80 + "\n")
        
        print(f"📄 Comparison report: {report_path}")


def main():
    if len(sys.argv) != 2:
        print("Usage: provider_compare.py <aggregated_dir>")
        sys.exit(1)
    
    agg_dir = Path(sys.argv[1])
    
    try:
        comparator = ProviderComparator(agg_dir)
        comparator.generate_all_comparisons()
        print("\n✅ Multi-provider comparison complete!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
