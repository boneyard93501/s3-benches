# Elbencho S3 Multi-Provider Benchmark

Enterprise-grade S3 performance benchmarking with advanced analytics, multi-provider comparison, and historical tracking.

## Features

- Multi-provider comparison (AWS, Impossible Cloud, Backblaze B2, Wasabi)
- 7 workload scenarios (small files, large objects, high concurrency, mixed)
- 14 advanced visualizations with statistical analysis
- TCO calculations and cost-effectiveness metrics
- Historical baseline tracking with regression detection
- Statistical rigor: confidence intervals, effect sizes, t-tests, percentiles

---

## Requirements

- Python 3.11+
- uv (package manager)
- Ansible 9.0+
- Remote Ubuntu VM with SSH access

### Install uv

**macOS:**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Linux:**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Or via Homebrew (macOS/Linux):
```bash
brew install uv
```

Verify installation:
```bash
uv --version
```

---

## Initial Setup

### 1. Create Credentials File

```bash
cat > .env << 'EOF'
# Impossible Cloud EU
IC_EU_ACCESS_KEY=your_ic_access_key_here
IC_EU_SECRET_KEY=your_ic_secret_key_here

# AWS US East (optional)
AWS_US_EAST_ACCESS_KEY=your_aws_access_key_here
AWS_US_EAST_SECRET_KEY=your_aws_secret_key_here

# Backblaze B2 US West (optional)
B2_US_WEST_ACCESS_KEY=your_b2_key_id_here
B2_US_WEST_SECRET_KEY=your_b2_app_key_here

# Wasabi US Central (optional)
WASABI_US_CENTRAL_ACCESS_KEY=your_wasabi_key_here
WASABI_US_CENTRAL_SECRET_KEY=your_wasabi_secret_here
EOF

vim .env  # Edit with actual credentials
```

Add `.env` to `.gitignore`.

### 2. Configure Remote Host

Edit `ansible/inventory.yml`:

```yaml
bench:
  ansible_host: YOUR_VM_IP_HERE
  ansible_user: ubuntu
  ansible_ssh_private_key_file: ~/.ssh/your_key
  ansible_python_interpreter: /usr/bin/python3.12
```

### 3. Configure Providers

Update bucket names in `config/providers.toml` as needed.

### 4. Create Python Environment

```bash
make venv      # Creates .venv/ and installs dependencies
```

### 5. Bootstrap Remote VM

```bash
make bootstrap  # Installs elbencho with S3 support
```

---

## Quick Start

```bash
source .venv/bin/activate

make run-quick    # Run benchmark
make collect      # Fetch CSVs from remote
make aggregate    # Merge into single CSV
make viz-advanced # Generate visualizations

# Or: make full-cycle  (all steps)
```

Results in `results/result_<timestamp>/visualization/`

---

## Available Workloads

| Workload | Size | Threads | Files | Description |
|----------|------|---------|-------|-------------|
| `quick` | 1GB | 4 | 4 | Fast validation |
| `full` | 10GB | 8 | 100 | Production benchmark |
| `small-files` | 100MB | 16 | 1000 | ML datasets |
| `large-objects` | 50GB | 4 | 10 | Video/backup |
| `high-concurrency` | 5GB | 32 | 50 | Stress test |
| `read-test` | 10GB | 8 | 100 | Read performance |
| `mixed` | 5GB | 16 | 50 | Read/write mix |

Run with: `make run WORKLOAD=<n>`

---

## Visualization Outputs

### Advanced Analytics (`make viz-advanced`)

9 files in `results/result_<timestamp>/visualization/`:

- `provider_comparison.png` - Side-by-side bars with confidence intervals
- `efficiency_analysis.png` - Per-thread metrics, scalability curves
- `latency_distribution.png` - Violin/box plots, percentiles
- `throughput_latency_analysis.png` - Performance tradeoff scatter
- `scalability_analysis.png` - Thread scaling, Amdahl's Law
- `performance_matrix.png` - Heatmap of metrics
- `statistical_summary.png` - CI, effect sizes, rankings
- `executive_dashboard.png` - Single-page KPI summary
- `detailed_report.txt` - Text analysis

### Provider Comparison (`make viz-compare`)

Requires 2+ providers. 5 files in `results/result_<timestamp>/comparison/`:

- `head_to_head.png` - Direct comparison
- `cost_effectiveness.png` - TCO analysis
- `performance_profiles.png` - Radar chart
- `workload_suitability.png` - Use case matrix
- `comparison_report.txt` - Recommendations

---

## Common Commands

```bash
# Benchmarking
make run WORKLOAD=<n>      # Specific workload
make run-quick                # Quick test
make run-all-workloads        # All 7 workloads
make compare-all              # Multi-provider comparison

# Analysis
make collect                  # Fetch CSVs from remote
make aggregate                # Merge CSVs
make viz-advanced             # Advanced visualizations
make viz-compare              # Provider comparison
make viz-all                  # All visualizations

# Baseline Tracking
make baseline-add             # Add to history
make baseline-check           # Check regressions (>10% drop)
make baseline-trends          # Plot trends

# Workflows
make full-cycle               # run → collect → aggregate → viz → baseline

# Utilities
make venv                     # Create Python environment
make bootstrap                # Install elbencho on remote
make verify                   # Check connectivity
make clean                    # Remove all results
make help                     # Show all commands
```

---

## Configuration

### Add S3 Provider

1. Add credentials to `.env`:
```bash
NEW_PROVIDER_ACCESS_KEY=your_key
NEW_PROVIDER_SECRET_KEY=your_secret
```

2. Add to `config/providers.toml`:
```toml
[[providers]]
id = "new-provider"
namespace = "NEW_PROVIDER"
endpoint = "https://s3.endpoint.com"
region = "us-east-1"
bucket = "benchmark-bucket"
```

### Add Custom Workload

Edit `config/workloads.yml`:

```yaml
workloads:
  my-test:
    size: 20G
    threads: 16
    blocksize: 16M
    num_files: 50
    mode: write
```

Run with: `make run WORKLOAD=my-test`

---

## Interpreting Results

### Performance Metrics

- **Throughput (MiB/s)** - Higher is better. Typical: 100-2000 MiB/s
- **IOPS** - Higher is better for small files. Good: 1000+
- **Latency (μs)** - Lower is better. Good: P95 < 10,000 μs

### Statistical Significance

- **Cohen's d ≥ 0.8** - Large effect size (meaningful difference)
- **p-value < 0.05** - Statistically significant
- **CV < 5%** - Very consistent performance

### Cost-Effectiveness

- Performance-per-dollar: Throughput / Storage_Cost (higher = better value)
- TCO = (Storage_GB × $/GB/mo) + (Egress_GB × $/GB)
- Storage costs: $0.004-0.023/GB/month
- Egress costs: $0.00-0.09/GB (Wasabi: free egress)

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| "No .latest_run marker" | Run `make collect` first |
| "No viz-advanced target" | Update Makefile with new targets |
| "Module interpreter not found" | `source .venv/bin/activate` |
| "No provider comparison" | Configure 2+ providers in `config/providers.toml` |
| "Import errors" | Run `make venv` and activate |
| "Baseline not tracking" | Run `make baseline-add` after first benchmark |

---

## Architecture

```
results/
├── result_YYYYMMDDTHHMMSS/
│   ├── raw/                  # Raw elbencho CSVs
│   ├── aggregated/           # Merged CSV
│   ├── visualization/        # 9 charts + report
│   └── comparison/           # 5 provider analysis files
├── trends/                   # Historical plots
└── baseline.json             # Performance history DB

scripts/
├── advanced_viz.py           # Visualizations (38KB)
├── provider_compare.py       # Multi-provider analysis (23KB)
├── baseline_tracker.py       # Historical tracking (15KB)
└── merge_csv.py              # CSV aggregation

config/
├── workloads.yml             # Workload definitions
└── providers.toml            # Provider configurations

ansible/
├── inventory.yml             # Remote host config
├── group_vars/all.yml        # Global variables
└── playbooks/                # Orchestration
```