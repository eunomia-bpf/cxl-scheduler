#!/usr/bin/env python3
"""Test single benchmark run with PCM monitoring"""

import subprocess
import sys
import os

# Add the directory to the path to import the module
sys.path.insert(0, '/root/cxl-scheduler/microbench')

from benchmark_visualization import run_benchmark

# Test with a small configuration
print("Testing benchmark with PCM monitoring...")
result = run_benchmark(num_threads=10, read_ratio=0.5)

print("\nBenchmark results:")
if result:
    for key, value in result.items():
        print(f"{key}: {value}")
else:
    print("Benchmark failed!")

# Also test the parsing function directly
from benchmark_visualization import parse_pcm_memory_output

# Get actual PCM output
print("\n\nTesting PCM output directly...")
cmd = ["timeout", "5", "sudo", "/root/cxl-scheduler/pcm/build/bin/pcm-memory", "-csv", "-silent", "1"]
proc = subprocess.run(cmd, capture_output=True, text=True)

if proc.stdout:
    print(f"PCM output length: {len(proc.stdout)}")
    print("First 500 chars:")
    print(proc.stdout[:500])
    
    metrics = parse_pcm_memory_output(proc.stdout)
    print("\nParsed metrics:")
    for key, value in metrics.items():
        print(f"{key}: {value}")
else:
    print("No PCM output captured")