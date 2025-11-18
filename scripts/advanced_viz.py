#!/usr/bin/env python3
"""
Advanced S3 Benchmark Visualization & Analytics
Comprehensive multi-provider performance analysis with statistical rigor
"""

import os
import sys
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
import warnings
warnings.filterwarnings('ignore')

# Publication-quality styling
plt.style.use('seaborn-v0_8-darkgrid')
sns.set_palette("husl")
FIGSIZE_WIDE = (16, 6)
FIGSIZE_TALL = (12, 8)
FIGSIZE_DASH = (20, 12)

class BenchmarkAnalyzer:
    """Advanced benchmark analysis with multi-provider comparison"""
    
    def __init__(self, agg_dir: str):
        self.agg_dir = Path(agg_dir).resolve()
        self.viz_dir = self.agg_dir.parent / 'visualization'
        self.viz_dir.mkdir(exist_ok=True)
        
        csv_path = self.agg_dir / 'merged.csv'
        if not csv_path.exists():
            raise FileNotFoundError(f"merged.csv not found: {csv_path}")
        
        self.df = pd.read_csv(csv_path)
        self._clean_data()
        self._extract_metadata()
        
    def _clean_data(self):
        """Clean and normalize data"""
        # Strip whitespace from column names
        self.df.columns = self.df.columns.str.strip()
        
        # Convert numeric columns
        for col in self.df.columns:
            if self.df[col].dtype == 'object':
                numeric = pd.to_numeric(
                    self.df[col].astype(str).str.replace(',', '').str.strip(),
                    errors='coerce'
                )
                if numeric.notna().sum() > 0:
                    self.df[col] = numeric
    
    def _extract_metadata(self):
        """Extract provider, workload, and test metadata"""
        # Try to extract provider from source_file or other columns
        if 'source_file' in self.df.columns:
            self.df['provider'] = self.df['source_file'].str.extract(r'bench-([^-]+)-')[0]
        
        # Extract workload type
        if 'source_file' in self.df.columns:
            self.df['workload'] = self.df['source_file'].str.extract(r'-([^-]+)-\d{8}')[0]
        
        # Identify key metric columns
        self.throughput_col = self._find_column([r'MiB/s\s*\[last\]', r'MiB/s\s*\[first\]', r'throughput'])
        self.iops_col = self._find_column([r'IOPS\s*\[last\]', r'IOPS\s*\[first\]', r'ops/s'])
        self.latency_col = self._find_column([r'IO lat us \[avg\]', r'Ent lat us \[avg\]', r'latency'])
        self.latency_p95_col = self._find_column([r'IO lat us \[95th]', r'lat.*95'])
        self.latency_p99_col = self._find_column([r'IO lat us \[99th]', r'lat.*99'])
        
    def _find_column(self, patterns: List[str]) -> Optional[str]:
        """Find column matching any pattern"""
        for pat in patterns:
            for col in self.df.columns:
                if re.search(pat, col, re.IGNORECASE):
                    return col
        return None
    
    def generate_all_visualizations(self):
        """Generate comprehensive visualization suite"""
        print("🎨 Generating advanced visualizations...")
        
        self.plot_provider_comparison()
        self.plot_performance_efficiency()
        self.plot_latency_distribution()
        self.plot_throughput_vs_latency()
        self.plot_scalability_analysis()
        self.plot_performance_matrix()
        self.plot_statistical_summary()
        self.create_executive_dashboard()
        self.generate_detailed_report()
        
        print(f"✅ All visualizations saved to: {self.viz_dir}")
    
    def plot_provider_comparison(self):
        """Side-by-side provider performance comparison"""
        if 'provider' not in self.df.columns:
            return
        
        fig, axes = plt.subplots(1, 3, figsize=FIGSIZE_WIDE)
        
        metrics = [
            (self.throughput_col, 'Throughput (MiB/s)', axes[0]),
            (self.iops_col, 'IOPS', axes[1]),
            (self.latency_col, 'Avg Latency (μs)', axes[2])
        ]
        
        for col, title, ax in metrics:
            if col and col in self.df.columns:
                data = self.df.groupby('provider')[col].agg(['mean', 'std', 'min', 'max'])
                
                x = np.arange(len(data))
                ax.bar(x, data['mean'], yerr=data['std'], capsize=5, alpha=0.7)
                ax.set_xticks(x)
                ax.set_xticklabels(data.index, rotation=45, ha='right')
                ax.set_ylabel(title, fontsize=11, fontweight='bold')
                ax.set_title(f'{title} by Provider', fontsize=12, fontweight='bold')
                ax.grid(axis='y', alpha=0.3)
                
                # Add value labels
                for i, (mean, std) in enumerate(zip(data['mean'], data['std'])):
                    ax.text(i, mean + std, f'{mean:.1f}', ha='center', va='bottom', fontsize=9)
        
        plt.suptitle('Multi-Provider Performance Comparison', fontsize=14, fontweight='bold', y=1.02)
        plt.tight_layout()
        plt.savefig(self.viz_dir / 'provider_comparison.png', dpi=150, bbox_inches='tight')
        plt.close()
    
    def plot_performance_efficiency(self):
        """Performance efficiency metrics (per-thread, per-file)"""
        if 'threads' not in self.df.columns or not self.throughput_col:
            return
        
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        
        # Throughput per thread
        if self.throughput_col in self.df.columns:
            self.df['throughput_per_thread'] = self.df[self.throughput_col] / self.df['threads']
            if 'provider' in self.df.columns:
                sns.barplot(data=self.df, x='provider', y='throughput_per_thread', ax=axes[0,0])
                axes[0,0].set_title('Throughput per Thread', fontweight='bold')
                axes[0,0].set_ylabel('MiB/s per thread')
            else:
                sns.barplot(data=self.df, x='threads', y='throughput_per_thread', ax=axes[0,0])
                axes[0,0].set_title('Throughput Efficiency vs Thread Count', fontweight='bold')
        
        # IOPS per thread
        if self.iops_col and self.iops_col in self.df.columns:
            self.df['iops_per_thread'] = self.df[self.iops_col] / self.df['threads']
            if 'provider' in self.df.columns:
                sns.barplot(data=self.df, x='provider', y='iops_per_thread', ax=axes[0,1])
                axes[0,1].set_title('IOPS per Thread', fontweight='bold')
                axes[0,1].set_ylabel('IOPS per thread')
            else:
                sns.barplot(data=self.df, x='threads', y='iops_per_thread', ax=axes[0,1])
                axes[0,1].set_title('IOPS Efficiency vs Thread Count', fontweight='bold')
        
        # Thread scaling efficiency
        if self.throughput_col in self.df.columns:
            thread_groups = self.df.groupby('threads')[self.throughput_col].mean()
            ideal_scaling = thread_groups.index * (thread_groups.iloc[0] / thread_groups.index[0])
            
            axes[1,0].plot(thread_groups.index, thread_groups.values, 'o-', label='Actual', linewidth=2)
            axes[1,0].plot(thread_groups.index, ideal_scaling, '--', label='Ideal (Linear)', linewidth=2)
            axes[1,0].set_xlabel('Thread Count')
            axes[1,0].set_ylabel('Throughput (MiB/s)')
            axes[1,0].set_title('Scalability: Actual vs Ideal', fontweight='bold')
            axes[1,0].legend()
            axes[1,0].grid(alpha=0.3)
            
            # Calculate efficiency
            efficiency = (thread_groups.values / ideal_scaling) * 100
            axes[1,1].plot(thread_groups.index, efficiency, 'o-', linewidth=2, color='green')
            axes[1,1].set_xlabel('Thread Count')
            axes[1,1].set_ylabel('Scaling Efficiency (%)')
            axes[1,1].set_title('Parallel Efficiency', fontweight='bold')
            axes[1,1].axhline(y=100, color='r', linestyle='--', alpha=0.5, label='100% (Ideal)')
            axes[1,1].grid(alpha=0.3)
            axes[1,1].legend()
        
        plt.suptitle('Performance Efficiency Analysis', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(self.viz_dir / 'efficiency_analysis.png', dpi=150, bbox_inches='tight')
        plt.close()
    
    def plot_latency_distribution(self):
        """Comprehensive latency distribution analysis"""
        if not self.latency_col or self.latency_col not in self.df.columns:
            return
        
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        
        # Violin plot
        if 'provider' in self.df.columns:
            sns.violinplot(data=self.df, x='provider', y=self.latency_col, ax=axes[0,0])
            axes[0,0].set_title('Latency Distribution by Provider', fontweight='bold')
        else:
            sns.violinplot(data=self.df, y=self.latency_col, ax=axes[0,0])
            axes[0,0].set_title('Overall Latency Distribution', fontweight='bold')
        axes[0,0].set_ylabel('Latency (μs)')
        
        # Box plot with outliers
        if 'provider' in self.df.columns:
            sns.boxplot(data=self.df, x='provider', y=self.latency_col, ax=axes[0,1])
            axes[0,1].set_title('Latency Variability (with outliers)', fontweight='bold')
        else:
            sns.boxplot(data=self.df, y=self.latency_col, ax=axes[0,1])
            axes[0,1].set_title('Latency Variability', fontweight='bold')
        
        # Histogram
        axes[1,0].hist(self.df[self.latency_col].dropna(), bins=30, edgecolor='black', alpha=0.7)
        axes[1,0].set_xlabel('Latency (μs)')
        axes[1,0].set_ylabel('Frequency')
        axes[1,0].set_title('Latency Histogram', fontweight='bold')
        axes[1,0].axvline(self.df[self.latency_col].median(), color='r', linestyle='--', 
                          label=f'Median: {self.df[self.latency_col].median():.0f}μs')
        axes[1,0].legend()
        
        # Percentile plot
        if 'provider' in self.df.columns:
            for provider in self.df['provider'].unique():
                prov_data = self.df[self.df['provider'] == provider][self.latency_col].dropna()
                percentiles = np.percentile(prov_data, range(0, 101, 5))
                axes[1,1].plot(range(0, 101, 5), percentiles, marker='o', label=provider)
            axes[1,1].set_title('Latency Percentiles by Provider', fontweight='bold')
            axes[1,1].legend()
        else:
            percentiles = np.percentile(self.df[self.latency_col].dropna(), range(0, 101, 5))
            axes[1,1].plot(range(0, 101, 5), percentiles, marker='o')
            axes[1,1].set_title('Latency Percentile Distribution', fontweight='bold')
        
        axes[1,1].set_xlabel('Percentile')
        axes[1,1].set_ylabel('Latency (μs)')
        axes[1,1].grid(alpha=0.3)
        
        plt.suptitle('Latency Distribution Analysis', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(self.viz_dir / 'latency_distribution.png', dpi=150, bbox_inches='tight')
        plt.close()
    
    def plot_throughput_vs_latency(self):
        """Throughput vs Latency tradeoff analysis"""
        if not self.throughput_col or not self.latency_col:
            return
        if self.throughput_col not in self.df.columns or self.latency_col not in self.df.columns:
            return
        
        fig, axes = plt.subplots(1, 2, figsize=FIGSIZE_WIDE)
        
        # Scatter plot
        if 'provider' in self.df.columns:
            for provider in self.df['provider'].unique():
                prov_data = self.df[self.df['provider'] == provider]
                axes[0].scatter(prov_data[self.throughput_col], prov_data[self.latency_col], 
                              s=100, alpha=0.6, label=provider)
        else:
            axes[0].scatter(self.df[self.throughput_col], self.df[self.latency_col], 
                          s=100, alpha=0.6)
        
        axes[0].set_xlabel('Throughput (MiB/s)', fontsize=11, fontweight='bold')
        axes[0].set_ylabel('Latency (μs)', fontsize=11, fontweight='bold')
        axes[0].set_title('Throughput vs Latency Tradeoff', fontsize=12, fontweight='bold')
        if 'provider' in self.df.columns:
            axes[0].legend()
        axes[0].grid(alpha=0.3)
        
        # Performance efficiency quadrant
        median_tp = self.df[self.throughput_col].median()
        median_lat = self.df[self.latency_col].median()
        
        if 'provider' in self.df.columns:
            for provider in self.df['provider'].unique():
                prov_data = self.df[self.df['provider'] == provider]
                avg_tp = prov_data[self.throughput_col].mean()
                avg_lat = prov_data[self.latency_col].mean()
                axes[1].scatter(avg_tp, avg_lat, s=200, alpha=0.7, label=provider)
                axes[1].annotate(provider, (avg_tp, avg_lat), fontsize=9, ha='center')
        
        axes[1].axhline(y=median_lat, color='gray', linestyle='--', alpha=0.5)
        axes[1].axvline(x=median_tp, color='gray', linestyle='--', alpha=0.5)
        axes[1].text(median_tp * 1.1, median_lat * 1.1, 'High Throughput\nHigh Latency', 
                    fontsize=9, alpha=0.6)
        axes[1].text(median_tp * 0.5, median_lat * 0.5, 'Low Throughput\nLow Latency', 
                    fontsize=9, alpha=0.6)
        axes[1].text(median_tp * 1.1, median_lat * 0.5, '✓ Optimal\n(High TP, Low Lat)', 
                    fontsize=10, alpha=0.8, fontweight='bold', color='green')
        
        axes[1].set_xlabel('Avg Throughput (MiB/s)', fontsize=11, fontweight='bold')
        axes[1].set_ylabel('Avg Latency (μs)', fontsize=11, fontweight='bold')
        axes[1].set_title('Performance Quadrant Analysis', fontsize=12, fontweight='bold')
        axes[1].grid(alpha=0.3)
        
        plt.tight_layout()
        plt.savefig(self.viz_dir / 'throughput_latency_analysis.png', dpi=150, bbox_inches='tight')
        plt.close()
    
    def plot_scalability_analysis(self):
        """Thread and concurrency scalability"""
        if 'threads' not in self.df.columns:
            return
        
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        
        # Throughput vs threads
        if self.throughput_col and self.throughput_col in self.df.columns:
            if 'provider' in self.df.columns:
                for provider in self.df['provider'].unique():
                    prov_data = self.df[self.df['provider'] == provider]
                    thread_perf = prov_data.groupby('threads')[self.throughput_col].mean()
                    axes[0,0].plot(thread_perf.index, thread_perf.values, 'o-', 
                                  label=provider, linewidth=2, markersize=8)
            else:
                thread_perf = self.df.groupby('threads')[self.throughput_col].mean()
                axes[0,0].plot(thread_perf.index, thread_perf.values, 'o-', linewidth=2, markersize=8)
            
            axes[0,0].set_xlabel('Thread Count')
            axes[0,0].set_ylabel('Throughput (MiB/s)')
            axes[0,0].set_title('Throughput Scalability', fontweight='bold')
            axes[0,0].grid(alpha=0.3)
            if 'provider' in self.df.columns:
                axes[0,0].legend()
        
        # IOPS vs threads
        if self.iops_col and self.iops_col in self.df.columns:
            if 'provider' in self.df.columns:
                for provider in self.df['provider'].unique():
                    prov_data = self.df[self.df['provider'] == provider]
                    thread_iops = prov_data.groupby('threads')[self.iops_col].mean()
                    axes[0,1].plot(thread_iops.index, thread_iops.values, 'o-', 
                                  label=provider, linewidth=2, markersize=8)
            else:
                thread_iops = self.df.groupby('threads')[self.iops_col].mean()
                axes[0,1].plot(thread_iops.index, thread_iops.values, 'o-', linewidth=2, markersize=8)
            
            axes[0,1].set_xlabel('Thread Count')
            axes[0,1].set_ylabel('IOPS')
            axes[0,1].set_title('IOPS Scalability', fontweight='bold')
            axes[0,1].grid(alpha=0.3)
            if 'provider' in self.df.columns:
                axes[0,1].legend()
        
        # Latency vs threads
        if self.latency_col and self.latency_col in self.df.columns:
            if 'provider' in self.df.columns:
                for provider in self.df['provider'].unique():
                    prov_data = self.df[self.df['provider'] == provider]
                    thread_lat = prov_data.groupby('threads')[self.latency_col].mean()
                    axes[1,0].plot(thread_lat.index, thread_lat.values, 'o-', 
                                  label=provider, linewidth=2, markersize=8)
            else:
                thread_lat = self.df.groupby('threads')[self.latency_col].mean()
                axes[1,0].plot(thread_lat.index, thread_lat.values, 'o-', linewidth=2, markersize=8)
            
            axes[1,0].set_xlabel('Thread Count')
            axes[1,0].set_ylabel('Latency (μs)')
            axes[1,0].set_title('Latency Under Load', fontweight='bold')
            axes[1,0].grid(alpha=0.3)
            if 'provider' in self.df.columns:
                axes[1,0].legend()
        
        # Amdahl's Law visualization
        if self.throughput_col in self.df.columns:
            thread_counts = sorted(self.df['threads'].unique())
            base_throughput = self.df[self.df['threads'] == thread_counts[0]][self.throughput_col].mean()
            
            # Estimate parallel fraction
            max_threads = max(thread_counts)
            max_throughput = self.df[self.df['threads'] == max_threads][self.throughput_col].mean()
            
            # Plot actual vs theoretical
            actual_speedup = [self.df[self.df['threads'] == t][self.throughput_col].mean() / base_throughput 
                            for t in thread_counts]
            
            axes[1,1].plot(thread_counts, actual_speedup, 'o-', label='Actual Speedup', 
                          linewidth=2, markersize=8)
            axes[1,1].plot(thread_counts, thread_counts, '--', label='Perfect Scaling', alpha=0.5)
            axes[1,1].set_xlabel('Thread Count')
            axes[1,1].set_ylabel('Speedup Factor')
            axes[1,1].set_title("Amdahl's Law: Speedup Analysis", fontweight='bold')
            axes[1,1].legend()
            axes[1,1].grid(alpha=0.3)
        
        plt.suptitle('Concurrency Scalability Analysis', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(self.viz_dir / 'scalability_analysis.png', dpi=150, bbox_inches='tight')
        plt.close()
    
    def plot_performance_matrix(self):
        """Heatmap matrix of performance metrics"""
        if 'provider' not in self.df.columns:
            return
        
        metrics = []
        metric_names = []
        
        if self.throughput_col and self.throughput_col in self.df.columns:
            metrics.append(self.throughput_col)
            metric_names.append('Throughput (MiB/s)')
        if self.iops_col and self.iops_col in self.df.columns:
            metrics.append(self.iops_col)
            metric_names.append('IOPS')
        if self.latency_col and self.latency_col in self.df.columns:
            metrics.append(self.latency_col)
            metric_names.append('Latency (μs)')
        
        if not metrics:
            return
        
        fig, axes = plt.subplots(1, len(metrics), figsize=(6*len(metrics), 5))
        if len(metrics) == 1:
            axes = [axes]
        
        for idx, (metric, name) in enumerate(zip(metrics, metric_names)):
            pivot = self.df.pivot_table(values=metric, index='provider', 
                                       columns='workload' if 'workload' in self.df.columns else 'threads',
                                       aggfunc='mean')
            
            sns.heatmap(pivot, annot=True, fmt='.1f', cmap='YlOrRd', ax=axes[idx], 
                       cbar_kws={'label': name})
            axes[idx].set_title(f'{name} Matrix', fontweight='bold')
            axes[idx].set_xlabel('Workload/Threads')
            axes[idx].set_ylabel('Provider')
        
        plt.suptitle('Performance Matrix Heatmaps', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(self.viz_dir / 'performance_matrix.png', dpi=150, bbox_inches='tight')
        plt.close()
    
    def plot_statistical_summary(self):
        """Statistical significance and confidence intervals"""
        if 'provider' not in self.df.columns or len(self.df['provider'].unique()) < 2:
            return
        
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        
        providers = self.df['provider'].unique()
        
        # Throughput comparison with confidence intervals
        if self.throughput_col and self.throughput_col in self.df.columns:
            means = []
            cis = []
            for prov in providers:
                data = self.df[self.df['provider'] == prov][self.throughput_col].dropna()
                means.append(data.mean())
                ci = stats.t.interval(0.95, len(data)-1, loc=data.mean(), 
                                     scale=stats.sem(data)) if len(data) > 1 else (data.mean(), data.mean())
                cis.append((ci[1] - data.mean(), data.mean() - ci[0]))
            
            cis_array = np.array(cis).T
            axes[0,0].bar(range(len(providers)), means, yerr=cis_array, capsize=5, alpha=0.7)
            axes[0,0].set_xticks(range(len(providers)))
            axes[0,0].set_xticklabels(providers, rotation=45, ha='right')
            axes[0,0].set_ylabel('Throughput (MiB/s)')
            axes[0,0].set_title('Throughput with 95% CI', fontweight='bold')
            axes[0,0].grid(axis='y', alpha=0.3)
        
        # Coefficient of Variation (stability metric)
        if self.throughput_col in self.df.columns:
            cv_data = []
            for prov in providers:
                data = self.df[self.df['provider'] == prov][self.throughput_col].dropna()
                cv = (data.std() / data.mean()) * 100 if data.mean() != 0 else 0
                cv_data.append(cv)
            
            axes[0,1].bar(range(len(providers)), cv_data, alpha=0.7, color='coral')
            axes[0,1].set_xticks(range(len(providers)))
            axes[0,1].set_xticklabels(providers, rotation=45, ha='right')
            axes[0,1].set_ylabel('Coefficient of Variation (%)')
            axes[0,1].set_title('Performance Consistency (lower = more stable)', fontweight='bold')
            axes[0,1].axhline(y=5, color='green', linestyle='--', alpha=0.5, label='5% threshold')
            axes[0,1].legend()
            axes[0,1].grid(axis='y', alpha=0.3)
        
        # Effect size (Cohen's d) between providers
        if len(providers) >= 2 and self.throughput_col in self.df.columns:
            effect_sizes = []
            comparisons = []
            for i, prov1 in enumerate(providers):
                for prov2 in providers[i+1:]:
                    data1 = self.df[self.df['provider'] == prov1][self.throughput_col].dropna()
                    data2 = self.df[self.df['provider'] == prov2][self.throughput_col].dropna()
                    
                    pooled_std = np.sqrt(((len(data1)-1)*data1.std()**2 + (len(data2)-1)*data2.std()**2) / 
                                        (len(data1)+len(data2)-2))
                    cohens_d = (data1.mean() - data2.mean()) / pooled_std if pooled_std != 0 else 0
                    
                    effect_sizes.append(abs(cohens_d))
                    comparisons.append(f'{prov1}\nvs\n{prov2}')
            
            colors = ['green' if es > 0.8 else 'orange' if es > 0.5 else 'red' for es in effect_sizes]
            axes[1,0].barh(range(len(comparisons)), effect_sizes, color=colors, alpha=0.7)
            axes[1,0].set_yticks(range(len(comparisons)))
            axes[1,0].set_yticklabels(comparisons, fontsize=9)
            axes[1,0].set_xlabel("Cohen's d (Effect Size)")
            axes[1,0].set_title('Statistical Significance Between Providers', fontweight='bold')
            axes[1,0].axvline(x=0.8, color='green', linestyle='--', alpha=0.5, label='Large effect')
            axes[1,0].axvline(x=0.5, color='orange', linestyle='--', alpha=0.5, label='Medium effect')
            axes[1,0].legend()
            axes[1,0].grid(axis='x', alpha=0.3)
        
        # Performance ranking with error bars
        if self.throughput_col in self.df.columns:
            ranking = []
            for prov in providers:
                data = self.df[self.df['provider'] == prov][self.throughput_col].dropna()
                ranking.append((prov, data.mean(), data.std()))
            
            ranking.sort(key=lambda x: x[1], reverse=True)
            names, means, stds = zip(*ranking)
            
            y_pos = range(len(names))
            axes[1,1].barh(y_pos, means, xerr=stds, capsize=5, alpha=0.7)
            axes[1,1].set_yticks(y_pos)
            axes[1,1].set_yticklabels(names)
            axes[1,1].set_xlabel('Throughput (MiB/s)')
            axes[1,1].set_title('Provider Performance Ranking', fontweight='bold')
            axes[1,1].grid(axis='x', alpha=0.3)
            
            # Add ranking medals
            medals = ['🥇', '🥈', '🥉']
            for i, (name, mean, std) in enumerate(ranking[:3]):
                if i < len(medals):
                    axes[1,1].text(mean + std, i, f' {medals[i]}', fontsize=16, va='center')
        
        plt.suptitle('Statistical Analysis & Significance Testing', fontsize=14, fontweight='bold')
        plt.tight_layout()
        plt.savefig(self.viz_dir / 'statistical_summary.png', dpi=150, bbox_inches='tight')
        plt.close()
    
    def create_executive_dashboard(self):
        """Single-page executive summary dashboard"""
        fig = plt.figure(figsize=FIGSIZE_DASH)
        gs = fig.add_gridspec(3, 3, hspace=0.3, wspace=0.3)
        
        # Title
        fig.suptitle('S3 Benchmark Executive Dashboard', fontsize=18, fontweight='bold', y=0.98)
        
        # Top row: Key metrics
        ax1 = fig.add_subplot(gs[0, :])
        self._add_key_metrics_panel(ax1)
        
        # Middle row
        ax2 = fig.add_subplot(gs[1, 0])
        self._add_provider_ranking(ax2)
        
        ax3 = fig.add_subplot(gs[1, 1])
        self._add_performance_quadrant(ax3)
        
        ax4 = fig.add_subplot(gs[1, 2])
        self._add_consistency_metric(ax4)
        
        # Bottom row
        ax5 = fig.add_subplot(gs[2, :2])
        self._add_throughput_trend(ax5)
        
        ax6 = fig.add_subplot(gs[2, 2])
        self._add_recommendations(ax6)
        
        plt.savefig(self.viz_dir / 'executive_dashboard.png', dpi=150, bbox_inches='tight')
        plt.close()
    
    def _add_key_metrics_panel(self, ax):
        """Top panel with key performance indicators"""
        ax.axis('off')
        
        metrics_text = "KEY PERFORMANCE INDICATORS\n\n"
        
        if self.throughput_col and self.throughput_col in self.df.columns:
            max_tp = self.df[self.throughput_col].max()
            avg_tp = self.df[self.throughput_col].mean()
            metrics_text += f"Max Throughput: {max_tp:.1f} MiB/s  |  Avg: {avg_tp:.1f} MiB/s\n"
        
        if self.iops_col and self.iops_col in self.df.columns:
            max_iops = self.df[self.iops_col].max()
            avg_iops = self.df[self.iops_col].mean()
            metrics_text += f"Max IOPS: {max_iops:.0f}  |  Avg: {avg_iops:.0f}\n"
        
        if self.latency_col and self.latency_col in self.df.columns:
            min_lat = self.df[self.latency_col].min()
            p95_lat = self.df[self.latency_col].quantile(0.95)
            metrics_text += f"Min Latency: {min_lat:.0f} μs  |  P95: {p95_lat:.0f} μs\n"
        
        if 'provider' in self.df.columns:
            metrics_text += f"\nProviders Tested: {len(self.df['provider'].unique())}"
        
        ax.text(0.5, 0.5, metrics_text, ha='center', va='center', fontsize=14, 
               bbox=dict(boxstyle='round,pad=1', facecolor='lightblue', alpha=0.3))
    
    def _add_provider_ranking(self, ax):
        """Provider performance ranking"""
        if 'provider' not in self.df.columns or not self.throughput_col:
            ax.axis('off')
            return
        
        ranking = self.df.groupby('provider')[self.throughput_col].mean().sort_values(ascending=True)
        ranking.plot(kind='barh', ax=ax, color='steelblue', alpha=0.7)
        ax.set_xlabel('Avg Throughput (MiB/s)')
        ax.set_title('Provider Ranking', fontweight='bold', fontsize=11)
        ax.grid(axis='x', alpha=0.3)
    
    def _add_performance_quadrant(self, ax):
        """Scatter plot of throughput vs latency"""
        if not self.throughput_col or not self.latency_col:
            ax.axis('off')
            return
        
        if 'provider' in self.df.columns:
            for prov in self.df['provider'].unique():
                prov_data = self.df[self.df['provider'] == prov]
                ax.scatter(prov_data[self.throughput_col], prov_data[self.latency_col], 
                          s=80, alpha=0.6, label=prov)
        else:
            ax.scatter(self.df[self.throughput_col], self.df[self.latency_col], s=80, alpha=0.6)
        
        ax.set_xlabel('Throughput (MiB/s)', fontsize=9)
        ax.set_ylabel('Latency (μs)', fontsize=9)
        ax.set_title('Performance Tradeoff', fontweight='bold', fontsize=11)
        if 'provider' in self.df.columns:
            ax.legend(fontsize=8)
        ax.grid(alpha=0.3)
    
    def _add_consistency_metric(self, ax):
        """Coefficient of variation by provider"""
        if 'provider' not in self.df.columns or not self.throughput_col:
            ax.axis('off')
            return
        
        cv_data = []
        providers = []
        for prov in self.df['provider'].unique():
            data = self.df[self.df['provider'] == prov][self.throughput_col].dropna()
            cv = (data.std() / data.mean()) * 100 if data.mean() != 0 else 0
            cv_data.append(cv)
            providers.append(prov)
        
        ax.bar(range(len(providers)), cv_data, alpha=0.7, color='coral')
        ax.set_xticks(range(len(providers)))
        ax.set_xticklabels(providers, rotation=45, ha='right', fontsize=8)
        ax.set_ylabel('CV (%)', fontsize=9)
        ax.set_title('Consistency Score\n(lower = better)', fontweight='bold', fontsize=11)
        ax.grid(axis='y', alpha=0.3)
    
    def _add_throughput_trend(self, ax):
        """Throughput scaling trend"""
        if not self.throughput_col or 'threads' not in self.df.columns:
            ax.axis('off')
            return
        
        if 'provider' in self.df.columns:
            for prov in self.df['provider'].unique():
                prov_data = self.df[self.df['provider'] == prov]
                trend = prov_data.groupby('threads')[self.throughput_col].mean()
                ax.plot(trend.index, trend.values, 'o-', label=prov, linewidth=2)
        else:
            trend = self.df.groupby('threads')[self.throughput_col].mean()
            ax.plot(trend.index, trend.values, 'o-', linewidth=2)
        
        ax.set_xlabel('Thread Count', fontsize=10)
        ax.set_ylabel('Throughput (MiB/s)', fontsize=10)
        ax.set_title('Scalability Trend', fontweight='bold', fontsize=11)
        if 'provider' in self.df.columns:
            ax.legend(fontsize=8)
        ax.grid(alpha=0.3)
    
    def _add_recommendations(self, ax):
        """Auto-generated recommendations"""
        ax.axis('off')
        
        recommendations = "RECOMMENDATIONS\n\n"
        
        if 'provider' in self.df.columns and self.throughput_col in self.df.columns:
            best_provider = self.df.groupby('provider')[self.throughput_col].mean().idxmax()
            recommendations += f"✓ Best performer: {best_provider}\n\n"
        
        if 'threads' in self.df.columns and self.throughput_col in self.df.columns:
            thread_perf = self.df.groupby('threads')[self.throughput_col].mean()
            optimal_threads = thread_perf.idxmax()
            recommendations += f"✓ Optimal threads: {optimal_threads}\n\n"
        
        if self.latency_col in self.df.columns:
            if self.df[self.latency_col].std() / self.df[self.latency_col].mean() > 0.3:
                recommendations += "⚠ High latency variance\n  Consider tuning\n\n"
        
        recommendations += "📊 See detailed reports\n   for analysis"
        
        ax.text(0.1, 0.5, recommendations, ha='left', va='center', fontsize=9,
               bbox=dict(boxstyle='round,pad=0.5', facecolor='lightyellow', alpha=0.5))
    
    def generate_detailed_report(self):
        """Generate comprehensive text report"""
        report_path = self.viz_dir / 'detailed_report.txt'
        
        with open(report_path, 'w') as f:
            f.write("=" * 80 + "\n")
            f.write("S3 BENCHMARK DETAILED ANALYSIS REPORT\n")
            f.write("=" * 80 + "\n\n")
            
            # Dataset overview
            f.write("DATASET OVERVIEW\n")
            f.write("-" * 80 + "\n")
            f.write(f"Total records: {len(self.df)}\n")
            f.write(f"Columns: {', '.join(self.df.columns)}\n\n")
            
            # Provider summary
            if 'provider' in self.df.columns:
                f.write("PROVIDER SUMMARY\n")
                f.write("-" * 80 + "\n")
                for prov in self.df['provider'].unique():
                    f.write(f"\n{prov}:\n")
                    prov_data = self.df[self.df['provider'] == prov]
                    
                    if self.throughput_col and self.throughput_col in prov_data.columns:
                        stats = prov_data[self.throughput_col].describe()
                        f.write(f"  Throughput: mean={stats['mean']:.1f}, std={stats['std']:.1f}, "
                               f"min={stats['min']:.1f}, max={stats['max']:.1f} MiB/s\n")
                    
                    if self.iops_col and self.iops_col in prov_data.columns:
                        stats = prov_data[self.iops_col].describe()
                        f.write(f"  IOPS: mean={stats['mean']:.0f}, std={stats['std']:.0f}, "
                               f"min={stats['min']:.0f}, max={stats['max']:.0f}\n")
                    
                    if self.latency_col and self.latency_col in prov_data.columns:
                        stats = prov_data[self.latency_col].describe()
                        f.write(f"  Latency: mean={stats['mean']:.0f}, p50={stats['50%']:.0f}, "
                               f"p95={prov_data[self.latency_col].quantile(0.95):.0f}, "
                               f"p99={prov_data[self.latency_col].quantile(0.99):.0f} μs\n")
                f.write("\n")
            
            # Statistical comparisons
            if 'provider' in self.df.columns and len(self.df['provider'].unique()) >= 2:
                f.write("STATISTICAL COMPARISONS\n")
                f.write("-" * 80 + "\n")
                
                providers = list(self.df['provider'].unique())
                if self.throughput_col and self.throughput_col in self.df.columns:
                    for i, prov1 in enumerate(providers):
                        for prov2 in providers[i+1:]:
                            data1 = self.df[self.df['provider'] == prov1][self.throughput_col].dropna()
                            data2 = self.df[self.df['provider'] == prov2][self.throughput_col].dropna()
                            
                            # T-test
                            t_stat, p_value = stats.ttest_ind(data1, data2)
                            significant = "YES" if p_value < 0.05 else "NO"
                            
                            f.write(f"\n{prov1} vs {prov2}:\n")
                            f.write(f"  Mean difference: {data1.mean() - data2.mean():.1f} MiB/s\n")
                            f.write(f"  T-statistic: {t_stat:.3f}\n")
                            f.write(f"  P-value: {p_value:.4f}\n")
                            f.write(f"  Statistically significant (p<0.05): {significant}\n")
                f.write("\n")
            
            # Recommendations
            f.write("RECOMMENDATIONS\n")
            f.write("-" * 80 + "\n")
            
            if 'provider' in self.df.columns and self.throughput_col in self.df.columns:
                best_tp = self.df.groupby('provider')[self.throughput_col].mean()
                f.write(f"✓ Highest throughput provider: {best_tp.idxmax()} "
                       f"({best_tp.max():.1f} MiB/s avg)\n")
            
            if self.latency_col in self.df.columns and 'provider' in self.df.columns:
                best_lat = self.df.groupby('provider')[self.latency_col].mean()
                f.write(f"✓ Lowest latency provider: {best_lat.idxmin()} "
                       f"({best_lat.min():.0f} μs avg)\n")
            
            if 'threads' in self.df.columns and self.throughput_col in self.df.columns:
                thread_eff = self.df.groupby('threads').agg({
                    self.throughput_col: 'mean'
                })
                thread_eff['efficiency'] = thread_eff[self.throughput_col] / thread_eff.index
                optimal_threads = thread_eff['efficiency'].idxmax()
                f.write(f"✓ Most efficient thread count: {optimal_threads}\n")
            
            f.write("\n" + "=" * 80 + "\n")
        
        print(f"📄 Detailed report: {report_path}")


def main():
    if len(sys.argv) != 2:
        print("Usage: advanced_viz.py <aggregated_dir>")
        sys.exit(1)
    
    agg_dir = sys.argv[1]
    
    try:
        analyzer = BenchmarkAnalyzer(agg_dir)
        analyzer.generate_all_visualizations()
        print("\n✅ Advanced visualization complete!")
        print(f"📁 Output directory: {analyzer.viz_dir}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
