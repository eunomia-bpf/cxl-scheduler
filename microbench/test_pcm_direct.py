#!/usr/bin/env python3
"""Test PCM parsing directly"""

import subprocess
import sys
import time

# Add the directory to the path to import the module
sys.path.insert(0, '/root/cxl-scheduler/microbench')

from benchmark_visualization import parse_pcm_memory_output

# Get actual PCM output
print("Testing PCM output collection...")
cmd = ["timeout", "5", "sudo", "/root/cxl-scheduler/pcm/build/bin/pcm-memory", "-csv", "-silent", "0.5"]

# Give PCM time to start
time.sleep(1)

proc = subprocess.run(cmd, capture_output=True, text=True)

if proc.stdout:
    print(f"PCM output length: {len(proc.stdout)}")
    print("First 500 chars:")
    print(proc.stdout[:500])
    print("\nLast 500 chars:")
    print(proc.stdout[-500:])
    
    print("\n\nParsing PCM output...")
    metrics = parse_pcm_memory_output(proc.stdout)
    print("\nParsed metrics:")
    for key, value in metrics.items():
        if value > 0:
            print(f"{key}: {value:.2f}")
else:
    print("No PCM output captured")
    
print("\n\nTesting with real data...")
# Test with some sample real data
sample_data = """,,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,System,System,System
Date,Time,Ch0Read,Ch0Write,Ch1Read,Ch1Write,Ch2Read,Ch2Write,Ch3Read,Ch3Write,Ch4Read,Ch4Write,Ch5Read,Ch5Write,Ch6Read,Ch6Write,Ch7Read,Ch7Write,Mem Read (MB/s),Mem Write (MB/s),NM hit rate,NM hits (M/s),NM misses (M/s),NM miss Bw (MB/s),Memory (MB/s),CXL.mem_P0Read,CXL.mem_P0Write,CXL.cache_P0dv->hst,CXL.cache_P0hst->dv,CXL.mem_P1Read,CXL.mem_P1Write,CXL.cache_P1dv->hst,CXL.cache_P1hst->dv,CXL.mem_P2Read,CXL.mem_P2Write,CXL.cache_P2dv->hst,CXL.cache_P2hst->dv,CXL.mem_P3Read,CXL.mem_P3Write,CXL.cache_P3dv->hst,CXL.cache_P3hst->dv,CXL.mem_P4Read,CXL.mem_P4Write,CXL.cache_P4dv->hst,CXL.cache_P4hst->dv,CXL.mem_P5Read,CXL.mem_P5Write,CXL.cache_P5dv->hst,CXL.cache_P5hst->dv,Read,Write,Memory
2025-08-07,06:43:20.713,   70.83,   41.70,   85.83,   41.71,  177.13,  109.96,  177.05,  110.00,   70.92,   41.74,   75.92,   41.71,  178.66,  110.01,  177.63,  109.96, 1013.96,  606.80,    0.00,    0.00,    0.00,     0.00, 1620.76,    0.00,    0.00,    0.00,    0.00,  831.09,  632.18,    0.00,    0.00,    0.00,    0.00,    0.00,    0.00,  861.70,  654.59,    0.00,    0.00,    0.00,    0.00,    0.00,    0.00,    0.00,    0.00,    0.00,    0.00,   1013.96,    606.80,   1620.76
2025-08-07,06:43:22.712,   64.59,   43.23,   94.59,   43.21,  150.52,   89.85,  155.29,   89.85,   63.63,   43.20,   63.13,   43.21,  151.67,   89.88,  176.88,   89.82,  920.30,  532.25,    0.00,    0.00,    0.00,     0.00, 1452.54,    0.00,    0.00,    0.00,    0.00, 3269.98, 1596.59,    0.00,    0.00,    0.00,    0.00,    0.00,    0.00, 3295.00, 1607.41,    0.00,    0.00,    0.00,    0.00,    0.00,    0.00,    0.00,    0.00,    0.00,    0.00,    920.30,    532.25,   1452.54"""

print("\nParsing sample data...")
metrics = parse_pcm_memory_output(sample_data)
print("\nParsed metrics from sample:")
for key, value in metrics.items():
    if value > 0:
        print(f"{key}: {value:.2f}")