#!/usr/bin/env python3
"""Test CXL bandwidth parsing"""

import sys
sys.path.insert(0, '/root/cxl-scheduler/microbench')

from benchmark_visualization import parse_pcm_memory_output

# Sample PCM output with CXL data
sample_output = """,,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,System,System,System
Date,Time,Ch0Read,Ch0Write,Ch1Read,Ch1Write,Ch2Read,Ch2Write,Ch3Read,Ch3Write,Ch4Read,Ch4Write,Ch5Read,Ch5Write,Ch6Read,Ch6Write,Ch7Read,Ch7Write,Mem Read (MB/s),Mem Write (MB/s),NM hit rate,NM hits (M/s),NM misses (M/s),NM miss Bw (MB/s),Memory (MB/s),CXL.mem_P0Read,CXL.mem_P0Write,CXL.cache_P0dv->hst,CXL.cache_P0hst->dv,CXL.mem_P1Read,CXL.mem_P1Write,CXL.cache_P1dv->hst,CXL.cache_P1hst->dv,CXL.mem_P2Read,CXL.mem_P2Write,CXL.cache_P2dv->hst,CXL.cache_P2hst->dv,CXL.mem_P3Read,CXL.mem_P3Write,CXL.cache_P3dv->hst,CXL.cache_P3hst->dv,CXL.mem_P4Read,CXL.mem_P4Write,CXL.cache_P4dv->hst,CXL.cache_P4hst->dv,CXL.mem_P5Read,CXL.mem_P5Write,CXL.cache_P5dv->hst,CXL.cache_P5hst->dv,Read,Write,Memory
2025-07-28,02:29:55.943, 3662.97, 1680.03, 3681.27, 1679.93,  266.14,  167.47,  266.73,  167.31, 3703.77, 1680.06, 3662.55, 1680.63,  266.31,  167.17,  266.35,  167.47,15776.10, 7390.07,    0.00,    0.00,    0.00,     0.00,23166.17, 1000.00,  500.00,    0.00,    0.00, 2000.00,  750.00,    0.00,    0.00, 1500.00,  600.00,    0.00,    0.00,  500.00,  250.00,    0.00,    0.00,    0.00,    0.00,    0.00,    0.00,  300.00,  150.00,    0.00,    0.00,  15776.10,   7390.07,  23166.17
2025-07-28,02:29:56.943, 2378.50, 1383.28, 2382.72, 1383.14,  217.50,  129.52,  217.68,  129.54, 2409.04, 1383.31, 2377.51, 1383.45,  218.20,  129.61,  217.58,  129.60,10418.72, 6051.45,    0.00,    0.00,    0.00,     0.00,16470.17, 1100.00,  550.00,    0.00,    0.00, 2100.00,  800.00,    0.00,    0.00, 1600.00,  650.00,    0.00,    0.00,  600.00,  300.00,    0.00,    0.00,    0.00,    0.00,    0.00,    0.00,  350.00,  175.00,    0.00,    0.00,  10418.72,   6051.45,  16470.17"""

print("Testing CXL bandwidth parsing...")
metrics = parse_pcm_memory_output(sample_output)

print("\nResults:")
print("=== System Memory Bandwidth ===")
print(f"System Read:  {metrics['system_read_bandwidth']:.2f} MB/s")
print(f"System Write: {metrics['system_write_bandwidth']:.2f} MB/s")
print(f"System Total: {metrics['system_total_bandwidth']:.2f} MB/s")

print("\n=== CXL Memory Bandwidth ===")
print(f"CXL Read:  {metrics['cxl_read_bandwidth']:.2f} MB/s")
print(f"CXL Write: {metrics['cxl_write_bandwidth']:.2f} MB/s")
print(f"CXL Total: {metrics['cxl_total_bandwidth']:.2f} MB/s")

if metrics['cxl_total_bandwidth'] > 0:
    cxl_percentage = (metrics['cxl_total_bandwidth'] / metrics['system_total_bandwidth']) * 100
    print(f"\nCXL contributes {cxl_percentage:.1f}% of total system memory bandwidth")