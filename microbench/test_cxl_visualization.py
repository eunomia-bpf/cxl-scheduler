#!/usr/bin/env python3
"""Test CXL visualization with sample data"""

import pandas as pd
import numpy as np
import os
import sys

sys.path.insert(0, '/root/cxl-scheduler/microbench')

from benchmark_visualization import create_test1_figures, create_test2_figures, ensure_dirs

# Create sample Test 1 data with CXL metrics
test1_data = []
read_ratios = np.arange(0.1, 1.0, 0.1)

for read_ratio in read_ratios:
    # Simulate decreasing bandwidth as read ratio increases
    total_system_bw = 100000 * (1 - read_ratio * 0.5)  # System bandwidth
    total_cxl_bw = 5000 * (1 - read_ratio * 0.7)      # CXL bandwidth (smaller scale)
    
    test1_data.append({
        'threads': 100,
        'read_ratio': read_ratio,
        # System bandwidth
        'read_bandwidth': total_system_bw * read_ratio,
        'write_bandwidth': total_system_bw * (1 - read_ratio),
        'total_bandwidth': total_system_bw,
        'system_read_bandwidth': total_system_bw * read_ratio,
        'system_write_bandwidth': total_system_bw * (1 - read_ratio),
        'system_total_bandwidth': total_system_bw,
        # CXL bandwidth
        'cxl_read_bandwidth': total_cxl_bw * read_ratio,
        'cxl_write_bandwidth': total_cxl_bw * (1 - read_ratio),
        'cxl_total_bandwidth': total_cxl_bw,
        # IOPS
        'read_iops': 1000000 * read_ratio,
        'write_iops': 1000000 * (1 - read_ratio),
        'total_iops': 1000000
    })

# Create sample Test 2 data with CXL metrics
test2_data = []
thread_counts = [2, 4, 8, 16, 32, 64, 128, 256, 512]

for threads in thread_counts:
    # Simulate scaling with diminishing returns
    scaling_factor = np.log2(threads) / np.log2(512)
    total_system_bw = 200000 * scaling_factor
    total_cxl_bw = 10000 * scaling_factor  # CXL scales similarly
    
    test2_data.append({
        'threads': threads,
        'read_ratio': 0.5,
        # System bandwidth
        'read_bandwidth': total_system_bw * 0.5,
        'write_bandwidth': total_system_bw * 0.5,
        'total_bandwidth': total_system_bw,
        'system_read_bandwidth': total_system_bw * 0.5,
        'system_write_bandwidth': total_system_bw * 0.5,
        'system_total_bandwidth': total_system_bw,
        # CXL bandwidth
        'cxl_read_bandwidth': total_cxl_bw * 0.5,
        'cxl_write_bandwidth': total_cxl_bw * 0.5,
        'cxl_total_bandwidth': total_cxl_bw,
        # IOPS
        'read_iops': 2000000 * scaling_factor * 0.5,
        'write_iops': 2000000 * scaling_factor * 0.5,
        'total_iops': 2000000 * scaling_factor
    })

# Create DataFrames
df_test1 = pd.DataFrame(test1_data)
df_test2 = pd.DataFrame(test2_data)

# Ensure directories exist
ensure_dirs()

print("Creating Test 1 figures with CXL data...")
create_test1_figures(df_test1)
print("Test 1 figures created successfully!")

print("\nCreating Test 2 figures with CXL data...")
create_test2_figures(df_test2)
print("Test 2 figures created successfully!")

print("\nGenerated figures:")
for fig in os.listdir('figures'):
    if fig.endswith('.png'):
        print(f"  - {fig}")

# Print sample data stats
print("\nTest 1 CXL bandwidth range:")
print(f"  Min: {df_test1['cxl_total_bandwidth'].min():.2f} MB/s")
print(f"  Max: {df_test1['cxl_total_bandwidth'].max():.2f} MB/s")

print("\nTest 2 CXL bandwidth range:")
print(f"  Min: {df_test2['cxl_total_bandwidth'].min():.2f} MB/s")
print(f"  Max: {df_test2['cxl_total_bandwidth'].max():.2f} MB/s")

print("\nCXL bandwidth as percentage of system bandwidth:")
print(f"  Test 1: {(df_test1['cxl_total_bandwidth'].mean() / df_test1['system_total_bandwidth'].mean() * 100):.1f}%")
print(f"  Test 2: {(df_test2['cxl_total_bandwidth'].mean() / df_test2['system_total_bandwidth'].mean() * 100):.1f}%")