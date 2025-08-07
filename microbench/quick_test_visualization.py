#!/usr/bin/env python3
"""Quick test of visualization with fewer data points"""

import subprocess
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import os
from datetime import datetime
import sys

# Add the directory to the path
sys.path.insert(0, '/root/cxl-scheduler/microbench')

from benchmark_visualization import run_benchmark, ensure_dirs

# Configuration for quick test
TEST_THREADS = 100
TEST_READ_RATIOS = [0.1, 0.3, 0.5, 0.7, 0.9]  # Just 5 data points

RESULTS_DIR = "benchmark_results"
FIGURES_DIR = "figures"

def main():
    ensure_dirs()
    
    print("Running quick benchmark test...")
    print(f"Threads: {TEST_THREADS}, Read ratios: {TEST_READ_RATIOS}")
    
    results = []
    
    for i, read_ratio in enumerate(TEST_READ_RATIOS):
        print(f"\nTest {i+1}/{len(TEST_READ_RATIOS)}: Threads={TEST_THREADS}, Read ratio={read_ratio}")
        
        metrics = run_benchmark(TEST_THREADS, read_ratio)
        
        if metrics:
            result = {
                'threads': TEST_THREADS,
                'read_ratio': read_ratio,
                **metrics
            }
            results.append(result)
            print(f"Results: Read={metrics['read_bandwidth']:.2f} MB/s, "
                  f"Write={metrics['write_bandwidth']:.2f} MB/s, "
                  f"Total={metrics['total_bandwidth']:.2f} MB/s")
        else:
            print("Benchmark failed!")
    
    # Save results
    df = pd.DataFrame(results)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_file = os.path.join(RESULTS_DIR, f'quick_test_{timestamp}.csv')
    df.to_csv(csv_file, index=False)
    print(f"\nResults saved to {csv_file}")
    
    # Create a simple plot
    if len(results) > 0:
        plt.figure(figsize=(10, 6))
        plt.plot(df['read_ratio'], df['total_bandwidth'], 'o-', linewidth=2, markersize=8, label='Total')
        plt.plot(df['read_ratio'], df['read_bandwidth'], 's-', linewidth=2, markersize=6, label='Read')
        plt.plot(df['read_ratio'], df['write_bandwidth'], '^-', linewidth=2, markersize=6, label='Write')
        plt.xlabel('Read Ratio')
        plt.ylabel('Bandwidth (MB/s)')
        plt.title(f'Quick Test: Bandwidth vs Read Ratio (Threads = {TEST_THREADS})')
        plt.grid(True, alpha=0.3)
        plt.legend()
        plt.tight_layout()
        
        plot_file = os.path.join(FIGURES_DIR, f'quick_test_{timestamp}.png')
        plt.savefig(plot_file, dpi=150)
        print(f"Plot saved to {plot_file}")
        
        # Print summary statistics
        print(f"\nSummary Statistics:")
        print(f"Max total bandwidth: {df['total_bandwidth'].max():.2f} MB/s")
        print(f"Optimal read ratio: {df.loc[df['total_bandwidth'].idxmax(), 'read_ratio']:.2f}")
        print(f"Mean bandwidth: {df['total_bandwidth'].mean():.2f} MB/s")

if __name__ == "__main__":
    main()