#!/usr/bin/env python3
"""Test single benchmark run with CXL monitoring"""

import subprocess
import sys
sys.path.insert(0, '/root/cxl-scheduler/microbench')

from benchmark_visualization import run_benchmark

# Test with a configuration that should show CXL traffic
print("Testing benchmark with CXL monitoring...")
print("Note: CXL traffic will only appear if:")
print("1. CXL devices are present in the system")
print("2. The benchmark is configured to use CXL memory")
print("3. PCM has CXL monitoring capabilities for your hardware\n")

result = run_benchmark(num_threads=20, read_ratio=0.5)

print("\nBenchmark results:")
if result:
    print("\n=== IOPS Metrics ===")
    print(f"Read IOPS:  {result['read_iops']:.2f}")
    print(f"Write IOPS: {result['write_iops']:.2f}")
    print(f"Total IOPS: {result['total_iops']:.2f}")
    
    print("\n=== System Memory Bandwidth ===")
    print(f"System Read:  {result['system_read_bandwidth']:.2f} MB/s")
    print(f"System Write: {result['system_write_bandwidth']:.2f} MB/s")
    print(f"System Total: {result['system_total_bandwidth']:.2f} MB/s")
    
    print("\n=== CXL Memory Bandwidth ===")
    print(f"CXL Read:  {result['cxl_read_bandwidth']:.2f} MB/s")
    print(f"CXL Write: {result['cxl_write_bandwidth']:.2f} MB/s")
    print(f"CXL Total: {result['cxl_total_bandwidth']:.2f} MB/s")
    
    if result['cxl_total_bandwidth'] > 0 and result['system_total_bandwidth'] > 0:
        cxl_percentage = (result['cxl_total_bandwidth'] / result['system_total_bandwidth']) * 100
        print(f"\nCXL contributes {cxl_percentage:.1f}% of total system memory bandwidth")
    else:
        print("\nNo CXL bandwidth detected. This could mean:")
        print("- No CXL devices are present")
        print("- The benchmark is not using CXL memory")
        print("- PCM doesn't support CXL monitoring on this system")
else:
    print("Benchmark failed!")