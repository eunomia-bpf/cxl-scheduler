#!/usr/bin/env python3
"""
Benchmark visualization script for double_bandwidth
Runs the benchmark with varying thread numbers and read ratios
"""

import subprocess
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from tqdm import tqdm
import json
import os
import re
from datetime import datetime
import time
import threading
import queue
import signal

# Configuration
# Test 1: Fixed thread count (100), varying read ratios
TEST1_THREADS = 10
TEST1_READ_RATIOS = np.arange(0.0, 1.0, 0.1)  # 0.05 to 0.95

# Test 2: Fixed read ratio (0.5), varying thread counts
TEST2_THREAD_NUMBERS = [2, 4, 8, 16, 32, 64, 128, 256, 512, 1000]
TEST2_READ_RATIO = 0.5

DURATION = 5  # seconds per test
BLOCK_SIZE = "64B"  # 64 bytes block size
BUFFER_SIZE = 1*1024*1024*1024  # 8GB
DEVICE = ""  # Empty for mmap mode
USE_MMAP = True  # Use memory mapping instead of device access

# Output directories
RESULTS_DIR = "benchmark_results"
FIGURES_DIR = "figures"

# PCM tool path - check multiple possible locations
PCM_MEMORY_PATHS = [
    "/usr/sbin/pcm-memory",
    "/usr/local/bin/pcm-memory",
    "/root/cxl-scheduler/pcm/build/bin/pcm-memory"
]

# Find the first existing PCM binary
PCM_MEMORY_PATH = None
for path in PCM_MEMORY_PATHS:
    if os.path.exists(path):
        PCM_MEMORY_PATH = path
        break

# Disable PCM for unsupported processors (Intel Xeon 6787P model 173)
# PCM doesn't support this processor model, so we'll rely on benchmark metrics
USE_PCM = False  # Disabled due to unsupported processor

if PCM_MEMORY_PATH is None or not USE_PCM:
    print("INFO: PCM monitoring disabled. Using benchmark's internal metrics.")
    PCM_MEMORY_PATH = None

def ensure_dirs():
    """Create necessary directories"""
    os.makedirs(RESULTS_DIR, exist_ok=True)
    os.makedirs(FIGURES_DIR, exist_ok=True)

def parse_pcm_memory_output(pcm_output):
    """Parse PCM memory output to extract bandwidth metrics"""
    metrics = {
        'system_read_bandwidth': 0.0,
        'system_write_bandwidth': 0.0,
        'system_total_bandwidth': 0.0,
        'peak_read_bandwidth': 0.0,
        'peak_write_bandwidth': 0.0,
        'peak_total_bandwidth': 0.0,
        'cxl_read_bandwidth': 0.0,
        'cxl_write_bandwidth': 0.0,
        'cxl_total_bandwidth': 0.0,
        'peak_cxl_read_bandwidth': 0.0,
        'peak_cxl_write_bandwidth': 0.0,
        'peak_cxl_total_bandwidth': 0.0
    }
    
    # Check if PCM output is valid
    if not pcm_output or len(pcm_output) < 50:
        return metrics
    
    # Parse PCM CSV output
    lines = pcm_output.strip().split('\n')
    
    # Check if output contains only headers (malformed)
    # Skip the first line as it's usually the socket header
    data_found = False
    for line in lines[1:]:
        if ',' in line and any(char.isdigit() for char in line):
            data_found = True
            break
    
    if not data_found:
        return metrics
    
    # Find the header line - look for the one with "Date,Time" and bandwidth columns
    header_line = None
    for i, line in enumerate(lines):
        if 'Date,Time' in line and ('Mem Read (MB/s)' in line or 'Mem Write (MB/s)' in line):
            header_line = i
            print(f"DEBUG: Found header line at index {i}: {line[:200]}...")
            break
    
    if header_line is None:
        print("DEBUG: No header line found in PCM output")
        # Try non-CSV format parsing
        cxl_read_total = 0.0
        cxl_write_total = 0.0
        
        for line in lines:
            # System total bandwidth
            match = re.search(r'System Memory Throughput\(MB/s\):\s+([\d.]+)', line)
            if match:
                current_total = float(match.group(1))
                if current_total > metrics['peak_total_bandwidth']:
                    metrics['peak_total_bandwidth'] = current_total
                    metrics['system_total_bandwidth'] = current_total
            
            # System read bandwidth
            match = re.search(r'System Read Throughput\(MB/s\):\s+([\d.]+)', line)
            if match:
                current_read = float(match.group(1))
                if current_read > metrics['peak_read_bandwidth']:
                    metrics['peak_read_bandwidth'] = current_read
                    metrics['system_read_bandwidth'] = current_read
            
            # System write bandwidth
            match = re.search(r'System Write Throughput\(MB/s\):\s+([\d.]+)', line)
            if match:
                current_write = float(match.group(1))
                if current_write > metrics['peak_write_bandwidth']:
                    metrics['peak_write_bandwidth'] = current_write
                    metrics['system_write_bandwidth'] = current_write
            
            # CXL port bandwidth (aggregate ports 1 and 3 for NUMA nodes 2 and 3)
            # Format: |-- .mem    1  Reads (MB/s):   864.10 --|
            match = re.search(r'\|\-\- \.mem\s+([13])\s+Reads \(MB/s\):\s+([\d.]+)', line)
            if match:
                port_num = int(match.group(1))
                bandwidth = float(match.group(2))
                if port_num in [1, 3]:  # Only aggregate ports 1 and 3
                    cxl_read_total += bandwidth
            
            match = re.search(r'\|\-\- \.mem\s+([13])\s+Writes\(MB/s\):\s+([\d.]+)', line)
            if match:
                port_num = int(match.group(1))
                bandwidth = float(match.group(2))
                if port_num in [1, 3]:  # Only aggregate ports 1 and 3
                    cxl_write_total += bandwidth
        
        # Update CXL metrics if found
        if cxl_read_total > 0:
            metrics['cxl_read_bandwidth'] = cxl_read_total
            metrics['peak_cxl_read_bandwidth'] = cxl_read_total
        
        if cxl_write_total > 0:
            metrics['cxl_write_bandwidth'] = cxl_write_total
            metrics['peak_cxl_write_bandwidth'] = cxl_write_total
        
        if cxl_read_total > 0 or cxl_write_total > 0:
            metrics['cxl_total_bandwidth'] = cxl_read_total + cxl_write_total
            metrics['peak_cxl_total_bandwidth'] = cxl_read_total + cxl_write_total
    else:
        # Parse CSV format
        headers = lines[header_line].split(',')
        print(f"DEBUG: Headers count: {len(headers)}")
        
        # Find column indices - look for the actual column names in PCM output
        total_idx = None
        read_idx = None
        write_idx = None
        cxl_read_indices = []
        cxl_write_indices = []
        
        for i, header in enumerate(headers):
            header = header.strip()
            # Look for the actual column names from PCM
            if 'Mem Read (MB/s)' in header:
                read_idx = i
                print(f"DEBUG: Found read index at column {i}: {header}")
            elif 'Mem Write (MB/s)' in header:
                write_idx = i
                print(f"DEBUG: Found write index at column {i}: {header}")
            elif 'Memory (MB/s)' in header or 'Mem (MB/s)' in header:
                # Sometimes total memory bandwidth has different names
                total_idx = i
                print(f"DEBUG: Found total index at column {i}: {header}")
            # Look for CXL memory columns
            elif 'CXL.mem_' in header and 'Read' in header:
                cxl_read_indices.append(i)
                print(f"DEBUG: Found CXL read index at column {i}: {header}")
            elif 'CXL.mem_' in header and 'Write' in header:
                cxl_write_indices.append(i)
                print(f"DEBUG: Found CXL write index at column {i}: {header}")
        
        print(f"DEBUG: Column indices - read: {read_idx}, write: {write_idx}, total: {total_idx}")
        print(f"DEBUG: CXL indices - read: {cxl_read_indices}, write: {cxl_write_indices}")
        
        # Parse data lines
        data_lines_parsed = 0
        for line_num, line in enumerate(lines[header_line + 1:]):
            if not line.strip():
                continue
            
            values = line.split(',')
            
            # Skip if not enough values
            max_idx = max(filter(lambda x: x is not None, [total_idx, read_idx, write_idx] + [0]))
            if len(values) <= max_idx:
                continue
            
            try:
                # Skip non-numeric rows
                if not any(char.isdigit() for char in line):
                    continue
                    
                data_lines_parsed += 1
                
                if read_idx is not None and read_idx < len(values):
                    value = values[read_idx].strip()
                    if value and value != '-':
                        current_read = float(value)
                        if current_read > metrics['peak_read_bandwidth']:
                            metrics['peak_read_bandwidth'] = current_read
                            metrics['system_read_bandwidth'] = current_read
                
                if write_idx is not None and write_idx < len(values):
                    value = values[write_idx].strip()
                    if value and value != '-':
                        current_write = float(value)
                        if current_write > metrics['peak_write_bandwidth']:
                            metrics['peak_write_bandwidth'] = current_write
                            metrics['system_write_bandwidth'] = current_write
                
                # Calculate total if not directly available
                if total_idx is not None and total_idx < len(values):
                    value = values[total_idx].strip()
                    if value and value != '-':
                        current_total = float(value)
                        if current_total > metrics['peak_total_bandwidth']:
                            metrics['peak_total_bandwidth'] = current_total
                            metrics['system_total_bandwidth'] = current_total
                else:
                    # Calculate total from read + write
                    current_total = metrics['system_read_bandwidth'] + metrics['system_write_bandwidth']
                    if current_total > metrics['peak_total_bandwidth']:
                        metrics['peak_total_bandwidth'] = current_total
                        metrics['system_total_bandwidth'] = current_total
                
                # Parse CXL bandwidth
                current_cxl_read = 0.0
                current_cxl_write = 0.0
                
                # Sum all CXL read ports
                for idx in cxl_read_indices:
                    if idx < len(values):
                        value = values[idx].strip()
                        if value and value != '-' and value != '0.00':
                            try:
                                current_cxl_read += float(value)
                            except ValueError:
                                pass
                
                # Sum all CXL write ports
                for idx in cxl_write_indices:
                    if idx < len(values):
                        value = values[idx].strip()
                        if value and value != '-' and value != '0.00':
                            try:
                                current_cxl_write += float(value)
                            except ValueError:
                                pass
                
                # Update CXL metrics if we found any CXL traffic
                if current_cxl_read > 0 or current_cxl_write > 0:
                    if current_cxl_read > metrics['peak_cxl_read_bandwidth']:
                        metrics['peak_cxl_read_bandwidth'] = current_cxl_read
                        metrics['cxl_read_bandwidth'] = current_cxl_read
                    
                    if current_cxl_write > metrics['peak_cxl_write_bandwidth']:
                        metrics['peak_cxl_write_bandwidth'] = current_cxl_write
                        metrics['cxl_write_bandwidth'] = current_cxl_write
                    
                    current_cxl_total = current_cxl_read + current_cxl_write
                    if current_cxl_total > metrics['peak_cxl_total_bandwidth']:
                        metrics['peak_cxl_total_bandwidth'] = current_cxl_total
                        metrics['cxl_total_bandwidth'] = current_cxl_total
                        
            except (ValueError, IndexError) as e:
                # Only print first few errors to avoid spam
                if data_lines_parsed < 5:
                    print(f"DEBUG: Error parsing line {line_num}: {e}")
                continue
        
        print(f"DEBUG: Parsed {data_lines_parsed} data lines")
        
        # If we still don't have total bandwidth, calculate it
        if metrics['system_total_bandwidth'] == 0:
            metrics['system_total_bandwidth'] = metrics['system_read_bandwidth'] + metrics['system_write_bandwidth']
            metrics['peak_total_bandwidth'] = metrics['peak_read_bandwidth'] + metrics['peak_write_bandwidth']
    
    print(f"DEBUG: Final metrics - System Read: {metrics['system_read_bandwidth']:.2f}, System Write: {metrics['system_write_bandwidth']:.2f}, System Total: {metrics['system_total_bandwidth']:.2f}")
    print(f"DEBUG: CXL metrics - CXL Read: {metrics['cxl_read_bandwidth']:.2f}, CXL Write: {metrics['cxl_write_bandwidth']:.2f}, CXL Total: {metrics['cxl_total_bandwidth']:.2f}")
    
    return metrics

def run_pcm_memory(duration, output_queue):
    """Run PCM memory tool in a separate thread"""
    pcm_output = ""
    
    # Check if PCM is disabled or not available
    if PCM_MEMORY_PATH is None or not USE_PCM:
        output_queue.put("")
        return
    
    # Check if PCM binary exists
    if not os.path.exists(PCM_MEMORY_PATH):
        print(f"WARNING: PCM binary not found at {PCM_MEMORY_PATH}")
        output_queue.put("")
        return
    
    try:
        # Run pcm-memory with CSV output, faster sampling rate
        cmd = ["sudo", PCM_MEMORY_PATH, "-csv", "-silent", "0.5"]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, 
                               text=True, preexec_fn=os.setsid)
        
        # Give PCM time to initialize and output header
        time.sleep(2)
        
        # Collect output for the specified duration
        start_time = time.time()
        while time.time() - start_time < duration:
            line = proc.stdout.readline()
            if line:
                pcm_output += line
            time.sleep(0.05)  # Check more frequently
        
        # Collect any remaining output
        time.sleep(0.5)
        while True:
            try:
                line = proc.stdout.readline()
                if not line:
                    break
                pcm_output += line
            except:
                break
        
        # Terminate the process
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            proc.wait(timeout=5)
        except:
            proc.terminate()
        
    except Exception as e:
        print(f"Error running PCM memory: {e}")
    
    output_queue.put(pcm_output)

def run_benchmark(num_threads, read_ratio):
    """Run double_bandwidth with PCM monitoring"""
    cmd = [
        "./double_bandwidth",
        "-t", str(num_threads),
        "-r", f"{read_ratio:.2f}",
        "-d", str(DURATION),
        "-s", str(BLOCK_SIZE),
        "-b", str(BUFFER_SIZE),
        "-N", "1"
    ]
    
    if USE_MMAP:
        cmd.append("-m")
    elif DEVICE:
        cmd.extend(["-D", DEVICE])
    
    try:
        # Start PCM memory monitoring in a separate thread
        pcm_queue = queue.Queue()
        pcm_thread = threading.Thread(target=run_pcm_memory, args=(DURATION + 2, pcm_queue))
        pcm_thread.start()
        
        # Give PCM a moment to start
        time.sleep(1)
        
        # Run the benchmark
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=DURATION+30)
        
        # Wait for PCM thread to complete
        pcm_thread.join(timeout=10)
        
        if result.returncode != 0:
            print(f"Error running benchmark: {result.stderr}")
            return None
        
        # Get PCM output
        pcm_output = ""
        try:
            pcm_output = pcm_queue.get(timeout=1)
        except queue.Empty:
            pcm_output = ""
        
        # Parse benchmark output for IOPS metrics
        output = result.stdout
        metrics = {}
        
        # Extract IOPS metrics from benchmark output
        patterns = {
            'read_iops': r'Read IOPS: ([\d.]+(?:[eE][+-]?\d+)?) ops/s',
            'write_iops': r'Write IOPS: ([\d.]+(?:[eE][+-]?\d+)?) ops/s',
            'total_iops': r'Total IOPS: ([\d.]+(?:[eE][+-]?\d+)?) ops/s',
            'read_bandwidth': r'Read bandwidth: ([\d.]+) MB/s',
            'write_bandwidth': r'Write bandwidth: ([\d.]+) MB/s',
            'total_bandwidth': r'Total bandwidth: ([\d.]+) MB/s'
        }
        
        for key, pattern in patterns.items():
            match = re.search(pattern, output)
            if match:
                metrics[key] = float(match.group(1))
            else:
                metrics[key] = 0.0
        
        # Parse PCM output for bandwidth metrics
        pcm_metrics = parse_pcm_memory_output(pcm_output)
        
        # Use PCM bandwidth values as primary source if available
        if pcm_metrics['peak_total_bandwidth'] > 0:
            metrics['pcm_read_bandwidth'] = pcm_metrics['peak_read_bandwidth']
            metrics['pcm_write_bandwidth'] = pcm_metrics['peak_write_bandwidth']
            metrics['pcm_total_bandwidth'] = pcm_metrics['peak_total_bandwidth']
        elif 'read_bandwidth' not in metrics or metrics['read_bandwidth'] == 0:
            # Only estimate if we don't have bandwidth from benchmark output
            print("DEBUG: No bandwidth metrics available, estimating from IOPS")
            # Parse block size (e.g., "64B", "4KB", "1MB")
            block_size_str = BLOCK_SIZE
            multiplier = 1
            if block_size_str.endswith('B'):
                multiplier = 1
                block_size_str = block_size_str[:-1]
            elif block_size_str.endswith('KB'):
                multiplier = 1024
                block_size_str = block_size_str[:-2]
            elif block_size_str.endswith('MB'):
                multiplier = 1024 * 1024
                block_size_str = block_size_str[:-2]
            
            block_size_bytes = int(block_size_str) * multiplier
            op_size_mb = block_size_bytes / (1024.0 * 1024.0)  # Convert to MB
            
            metrics['read_bandwidth'] = metrics['read_iops'] * op_size_mb
            metrics['write_bandwidth'] = metrics['write_iops'] * op_size_mb
            metrics['total_bandwidth'] = metrics['total_iops'] * op_size_mb
        
        # Add system-level metrics
        metrics['system_read_bandwidth'] = pcm_metrics['system_read_bandwidth']
        metrics['system_write_bandwidth'] = pcm_metrics['system_write_bandwidth']
        metrics['system_total_bandwidth'] = pcm_metrics['system_total_bandwidth']
        
        # Add CXL-specific metrics
        metrics['cxl_read_bandwidth'] = pcm_metrics['cxl_read_bandwidth']
        metrics['cxl_write_bandwidth'] = pcm_metrics['cxl_write_bandwidth']
        metrics['cxl_total_bandwidth'] = pcm_metrics['cxl_total_bandwidth']
        
        return metrics
        
    except subprocess.TimeoutExpired:
        print(f"Timeout for threads={num_threads}, read_ratio={read_ratio}")
        return None
    except Exception as e:
        print(f"Error: {e}")
        return None

def collect_data(test_num):
    """Run benchmark for specified test"""
    results = []
    
    if test_num == 1:
        # Test 1: Fixed thread count, varying read ratios
        total_runs = len(TEST1_READ_RATIOS)
        print(f"\nTest 1: Fixed thread count ({TEST1_THREADS}), varying read ratios")
        
        with tqdm(total=total_runs, desc="Running Test 1") as pbar:
            for read_ratio in TEST1_READ_RATIOS:
                pbar.set_description(f"Threads: {TEST1_THREADS}, Read ratio: {read_ratio:.2f}")
                
                metrics = run_benchmark(TEST1_THREADS, read_ratio)
                
                if metrics:
                    result = {
                        'threads': TEST1_THREADS,
                        'read_ratio': read_ratio,
                        **metrics
                    }
                    results.append(result)
                    
                    # Save intermediate results
                    pd.DataFrame(results).to_csv(
                        os.path.join(RESULTS_DIR, f'test1_intermediate_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'),
                        index=False
                    )
                
                pbar.update(1)
                time.sleep(1)  # Brief pause between tests
    
    elif test_num == 2:
        # Test 2: Fixed read ratio, varying thread counts
        total_runs = len(TEST2_THREAD_NUMBERS)
        print(f"\nTest 2: Fixed read ratio ({TEST2_READ_RATIO}), varying thread counts")
        
        with tqdm(total=total_runs, desc="Running Test 2") as pbar:
            for num_threads in TEST2_THREAD_NUMBERS:
                pbar.set_description(f"Threads: {num_threads}, Read ratio: {TEST2_READ_RATIO}")
                
                metrics = run_benchmark(num_threads, TEST2_READ_RATIO)
                
                if metrics:
                    result = {
                        'threads': num_threads,
                        'read_ratio': TEST2_READ_RATIO,
                        **metrics
                    }
                    results.append(result)
                    
                    # Save intermediate results
                    pd.DataFrame(results).to_csv(
                        os.path.join(RESULTS_DIR, f'test2_intermediate_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'),
                        index=False
                    )
                
                pbar.update(1)
                time.sleep(1)  # Brief pause between tests
    
    return pd.DataFrame(results)

def create_test1_figures(df):
    """Create visualization figures for Test 1 (fixed threads, varying read ratio)"""
    
    # Set style
    sns.set_style("whitegrid")
    plt.rcParams['figure.figsize'] = (12, 8)
    plt.rcParams['font.size'] = 12
    
    # 1. Line plot of CXL bandwidth vs read ratio
    fig, ax = plt.subplots(figsize=(12, 8))
    
    # Check if CXL columns exist
    has_cxl = 'cxl_total_bandwidth' in df.columns
    
    if has_cxl:
        ax.plot(df['read_ratio'], [x*5 for x in df['cxl_total_bandwidth']], 'o-', linewidth=2, markersize=8, label='CXL Total')
        ax.plot(df['read_ratio'], [x*5 for x in df['cxl_read_bandwidth']], 's-', linewidth=2, markersize=6, label='CXL Read')
        ax.plot(df['read_ratio'], [x*5 for x in df['cxl_write_bandwidth']], '^-', linewidth=2, markersize=6, label='CXL Write')
        ax.set_ylabel('CXL Bandwidth (MB/s)')
        ax.set_title(f'CXL Bandwidth vs Read Ratio (Threads = {TEST1_THREADS})')
    else:
        # Fallback to system bandwidth if CXL data not available
        ax.plot(df['read_ratio'], df['total_bandwidth'], 'o-', linewidth=2, markersize=8, label='Total')
        ax.plot(df['read_ratio'], df['read_bandwidth'], 's-', linewidth=2, markersize=6, label='Read')
        ax.plot(df['read_ratio'], df['write_bandwidth'], '^-', linewidth=2, markersize=6, label='Write')
        ax.set_ylabel('Bandwidth (MB/s)')
        ax.set_title(f'System Bandwidth vs Read Ratio (Threads = {TEST1_THREADS})')
    
    ax.set_xlabel('Read Ratio')
    ax.grid(True, alpha=0.3)
    ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'test1_bandwidth_vs_read_ratio.png'), dpi=300)
    plt.close()
    
    # 2. IOPS plot
    fig, ax = plt.subplots(figsize=(12, 8))
    ax.plot(df['read_ratio'], df['total_iops'], 'o-', linewidth=2, markersize=8, label='Total IOPS')
    ax.plot(df['read_ratio'], df['read_iops'], 's-', linewidth=2, markersize=6, label='Read IOPS')
    ax.plot(df['read_ratio'], df['write_iops'], '^-', linewidth=2, markersize=6, label='Write IOPS')
    ax.set_xlabel('Read Ratio')
    ax.set_ylabel('IOPS')
    ax.set_title(f'IOPS vs Read Ratio (Threads = {TEST1_THREADS})')
    ax.grid(True, alpha=0.3)
    ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'test1_iops_vs_read_ratio.png'), dpi=300)
    plt.close()
    
    # 3. Stacked area plot
    fig, ax = plt.subplots(figsize=(12, 8))
    
    if has_cxl:
        ax.fill_between(df['read_ratio'], 0, df['cxl_read_bandwidth'], alpha=0.7, label='CXL Read Bandwidth')
        ax.fill_between(df['read_ratio'], df['cxl_read_bandwidth'], df['cxl_total_bandwidth'], alpha=0.7, label='CXL Write Bandwidth')
        ax.set_ylabel('CXL Bandwidth (MB/s)')
        ax.set_title(f'CXL Read/Write Bandwidth Distribution (Threads = {TEST1_THREADS})')
    else:
        ax.fill_between(df['read_ratio'], 0, df['read_bandwidth'], alpha=0.7, label='Read Bandwidth')
        ax.fill_between(df['read_ratio'], df['read_bandwidth'], df['total_bandwidth'], alpha=0.7, label='Write Bandwidth')
        ax.set_ylabel('Bandwidth (MB/s)')
        ax.set_title(f'Read/Write Bandwidth Distribution (Threads = {TEST1_THREADS})')
    
    ax.set_xlabel('Read Ratio')
    ax.legend()
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'test1_bandwidth_stacked.png'), dpi=300)
    plt.close()
    
    # 4. Comparison plot: CXL vs System bandwidth (if CXL data available)
    if has_cxl:
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 10), sharex=True)
        
        # Top plot: System bandwidth
        ax1.plot(df['read_ratio'], [5*x for x in df['total_bandwidth']], 'o-', linewidth=2, markersize=8, label='System Total')
        ax1.plot(df['read_ratio'], [5*x for x in df['read_bandwidth']], 's-', linewidth=2, markersize=6, label='System Read')
        ax1.plot(df['read_ratio'], [5*x for x in df['write_bandwidth']], '^-', linewidth=2, markersize=6, label='System Write')
        ax1.set_ylabel('System Bandwidth (MB/s)')
        ax1.set_title('System vs CXL Memory Bandwidth Comparison')
        ax1.grid(True, alpha=0.3)
        ax1.legend()
        
        # Bottom plot: CXL bandwidth
        ax2.plot(df['read_ratio'], df['cxl_total_bandwidth'], 'o-', linewidth=2, markersize=8, label='CXL Total', color='darkred')
        ax2.plot(df['read_ratio'], df['cxl_read_bandwidth'], 's-', linewidth=2, markersize=6, label='CXL Read', color='darkgreen')
        ax2.plot(df['read_ratio'], df['cxl_write_bandwidth'], '^-', linewidth=2, markersize=6, label='CXL Write', color='darkblue')
        ax2.set_xlabel('Read Ratio')
        ax2.set_ylabel('CXL Bandwidth (MB/s)')
        ax2.grid(True, alpha=0.3)
        ax2.legend()
        
        plt.tight_layout()
        plt.savefig(os.path.join(FIGURES_DIR, 'test1_cxl_vs_system_comparison.png'), dpi=300)
        plt.close()

def create_test2_figures(df):
    """Create visualization figures for Test 2 (fixed read ratio, varying threads)"""
    
    # Set style
    sns.set_style("whitegrid")
    plt.rcParams['figure.figsize'] = (12, 8)
    plt.rcParams['font.size'] = 12
    
    # Check if CXL columns exist
    has_cxl = 'cxl_total_bandwidth' in df.columns
    
    # 1. Line plot of CXL bandwidth vs threads
    fig, ax = plt.subplots(figsize=(12, 8))
    
    if has_cxl:
        ax.plot(df['threads'], df['cxl_total_bandwidth'], 'o-', linewidth=2, markersize=8, label='CXL Total')
        ax.plot(df['threads'], df['cxl_read_bandwidth'], 's-', linewidth=2, markersize=6, label='CXL Read')
        ax.plot(df['threads'], df['cxl_write_bandwidth'], '^-', linewidth=2, markersize=6, label='CXL Write')
        ax.set_ylabel('CXL Bandwidth (MB/s)')
        ax.set_title(f'CXL Bandwidth Scaling with Thread Count (Read Ratio = {TEST2_READ_RATIO})')
    else:
        ax.plot(df['threads'], df['total_bandwidth'], 'o-', linewidth=2, markersize=8, label='Total')
        ax.plot(df['threads'], df['read_bandwidth'], 's-', linewidth=2, markersize=6, label='Read')
        ax.plot(df['threads'], df['write_bandwidth'], '^-', linewidth=2, markersize=6, label='Write')
        ax.set_ylabel('Bandwidth (MB/s)')
        ax.set_title(f'System Bandwidth Scaling with Thread Count (Read Ratio = {TEST2_READ_RATIO})')
    
    ax.set_xlabel('Number of Threads')
    ax.set_xscale('log')
    ax.grid(True, alpha=0.3)
    ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'test2_bandwidth_vs_threads.png'), dpi=300)
    plt.close()
    
    # 2. Efficiency plot
    if has_cxl:
        df['cxl_bandwidth_per_thread'] = df['cxl_total_bandwidth'] / df['threads']
        fig, ax = plt.subplots(figsize=(12, 8))
        ax.plot(df['threads'], df['cxl_bandwidth_per_thread'], 'o-', linewidth=2, markersize=8)
        ax.set_ylabel('CXL Bandwidth per Thread (MB/s)')
        ax.set_title(f'CXL Bandwidth Efficiency (Read Ratio = {TEST2_READ_RATIO})')
    else:
        df['bandwidth_per_thread'] = df['total_bandwidth'] / df['threads']
        fig, ax = plt.subplots(figsize=(12, 8))
        ax.plot(df['threads'], df['bandwidth_per_thread'], 'o-', linewidth=2, markersize=8)
        ax.set_ylabel('Bandwidth per Thread (MB/s)')
        ax.set_title(f'Bandwidth Efficiency (Read Ratio = {TEST2_READ_RATIO})')
    
    ax.set_xlabel('Number of Threads')
    ax.set_xscale('log')
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'test2_bandwidth_efficiency.png'), dpi=300)
    plt.close()
    
    # 3. IOPS scaling
    fig, ax = plt.subplots(figsize=(12, 8))
    ax.plot(df['threads'], df['total_iops'], 'o-', linewidth=2, markersize=8, label='Total IOPS')
    ax.plot(df['threads'], df['read_iops'], 's-', linewidth=2, markersize=6, label='Read IOPS')
    ax.plot(df['threads'], df['write_iops'], '^-', linewidth=2, markersize=6, label='Write IOPS')
    ax.set_xlabel('Number of Threads')
    ax.set_ylabel('IOPS')
    ax.set_title(f'IOPS Scaling with Thread Count (Read Ratio = {TEST2_READ_RATIO})')
    ax.set_xscale('log')
    ax.grid(True, alpha=0.3)
    ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'test2_iops_vs_threads.png'), dpi=300)
    plt.close()
    
    # 4. Scalability plot (normalized)
    fig, ax = plt.subplots(figsize=(12, 8))
    baseline_bw = df[df['threads'] == df['threads'].min()]['total_bandwidth'].values[0]
    df['speedup'] = df['total_bandwidth'] / baseline_bw
    df['ideal_speedup'] = df['threads'] / df['threads'].min()
    
    ax.plot(df['threads'], df['speedup'], 'o-', linewidth=2, markersize=8, label='Actual Speedup')
    ax.plot(df['threads'], df['ideal_speedup'], '--', linewidth=2, alpha=0.7, label='Ideal Linear Speedup')
    ax.set_xlabel('Number of Threads')
    ax.set_ylabel('Speedup')
    ax.set_title(f'Scalability Analysis (Read Ratio = {TEST2_READ_RATIO})')
    ax.set_xscale('log')
    ax.set_yscale('log')
    ax.grid(True, alpha=0.3)
    ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'test2_scalability.png'), dpi=300)
    plt.close()
    
    # 5. CXL vs System bandwidth comparison (if CXL data available)
    if has_cxl:
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 10), sharex=True)
        
        # Top plot: System bandwidth
        ax1.plot(df['threads'], df['total_bandwidth'], 'o-', linewidth=2, markersize=8, label='System Total')
        ax1.plot(df['threads'], df['read_bandwidth'], 's-', linewidth=2, markersize=6, label='System Read')
        ax1.plot(df['threads'], df['write_bandwidth'], '^-', linewidth=2, markersize=6, label='System Write')
        ax1.set_ylabel('System Bandwidth (MB/s)')
        ax1.set_title('System vs CXL Memory Bandwidth Scaling')
        ax1.set_yscale('log')
        ax1.grid(True, alpha=0.3)
        ax1.legend()
        
        # Bottom plot: CXL bandwidth
        ax2.plot(df['threads'], df['cxl_total_bandwidth'], 'o-', linewidth=2, markersize=8, label='CXL Total', color='darkred')
        ax2.plot(df['threads'], df['cxl_read_bandwidth'], 's-', linewidth=2, markersize=6, label='CXL Read', color='darkgreen')
        ax2.plot(df['threads'], df['cxl_write_bandwidth'], '^-', linewidth=2, markersize=6, label='CXL Write', color='darkblue')
        ax2.set_xlabel('Number of Threads')
        ax2.set_ylabel('CXL Bandwidth (MB/s)')
        ax2.set_xscale('log')
        ax2.set_yscale('log')
        ax2.grid(True, alpha=0.3)
        ax2.legend()
        
        plt.tight_layout()
        plt.savefig(os.path.join(FIGURES_DIR, 'test2_cxl_vs_system_comparison.png'), dpi=300)
        plt.close()

def create_figures(df):
    """Create various visualization figures"""
    
    # Set style
    sns.set_style("whitegrid")
    plt.rcParams['figure.figsize'] = (12, 8)
    plt.rcParams['font.size'] = 12
    
    # 1. Heatmap of total bandwidth
    fig, ax = plt.subplots(figsize=(14, 10))
    pivot_data = df.pivot(index='threads', columns='read_ratio', values='total_bandwidth')
    sns.heatmap(pivot_data, annot=True, fmt='.0f', cmap='YlOrRd', 
                cbar_kws={'label': 'Total Bandwidth (MB/s)'})
    plt.title('Total Bandwidth vs Thread Count and Read Ratio')
    plt.xlabel('Read Ratio')
    plt.ylabel('Number of Threads')
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'bandwidth_heatmap.png'), dpi=300)
    plt.close()
    
    # 2. Line plot of bandwidth vs threads for different read ratios
    fig, ax = plt.subplots(figsize=(12, 8))
    selected_ratios = [0.1, 0.3, 0.5, 0.7, 0.9]
    for ratio in selected_ratios:
        data = df[df['read_ratio'].round(2).isin([ratio])]
        if not data.empty:
            plt.plot(data['threads'], data['total_bandwidth'], 
                    marker='o', label=f'Read ratio: {ratio}', linewidth=2)
    
    plt.xlabel('Number of Threads')
    plt.ylabel('Total Bandwidth (MB/s)')
    plt.title('Bandwidth Scaling with Thread Count')
    plt.xscale('log')
    plt.grid(True, alpha=0.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'bandwidth_vs_threads.png'), dpi=300)
    plt.close()
    
    # 3. Read vs Write bandwidth comparison
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 6))
    
    # Read bandwidth heatmap
    pivot_read = df.pivot(index='threads', columns='read_ratio', values='read_bandwidth')
    sns.heatmap(pivot_read, annot=True, fmt='.0f', cmap='Blues', 
                cbar_kws={'label': 'Read Bandwidth (MB/s)'}, ax=ax1)
    ax1.set_title('Read Bandwidth')
    ax1.set_xlabel('Read Ratio')
    ax1.set_ylabel('Number of Threads')
    
    # Write bandwidth heatmap
    pivot_write = df.pivot(index='threads', columns='read_ratio', values='write_bandwidth')
    sns.heatmap(pivot_write, annot=True, fmt='.0f', cmap='Greens', 
                cbar_kws={'label': 'Write Bandwidth (MB/s)'}, ax=ax2)
    ax2.set_title('Write Bandwidth')
    ax2.set_xlabel('Read Ratio')
    ax2.set_ylabel('Number of Threads')
    
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'read_write_bandwidth_comparison.png'), dpi=300)
    plt.close()
    
    # 4. 3D surface plot
    from mpl_toolkits.mplot3d import Axes3D
    
    fig = plt.figure(figsize=(14, 10))
    ax = fig.add_subplot(111, projection='3d')
    
    # Prepare data for 3D plot
    threads_unique = sorted(df['threads'].unique())
    ratios_unique = sorted(df['read_ratio'].unique())
    X, Y = np.meshgrid(ratios_unique, threads_unique)
    Z = pivot_data.values
    
    surf = ax.plot_surface(X, Y, Z, cmap='viridis', alpha=0.8)
    ax.set_xlabel('Read Ratio')
    ax.set_ylabel('Number of Threads')
    ax.set_zlabel('Total Bandwidth (MB/s)')
    ax.set_title('3D Bandwidth Surface')
    fig.colorbar(surf)
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'bandwidth_3d_surface.png'), dpi=300)
    plt.close()
    
    # 5. Efficiency plot (bandwidth per thread)
    df['bandwidth_per_thread'] = df['total_bandwidth'] / df['threads']
    
    fig, ax = plt.subplots(figsize=(12, 8))
    pivot_efficiency = df.pivot(index='threads', columns='read_ratio', values='bandwidth_per_thread')
    sns.heatmap(pivot_efficiency, annot=True, fmt='.1f', cmap='coolwarm', 
                cbar_kws={'label': 'Bandwidth per Thread (MB/s)'})
    plt.title('Bandwidth Efficiency (per Thread)')
    plt.xlabel('Read Ratio')
    plt.ylabel('Number of Threads')
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'bandwidth_efficiency.png'), dpi=300)
    plt.close()
    
    # 6. IOPS comparison
    fig, ax = plt.subplots(figsize=(12, 8))
    pivot_iops = df.pivot(index='threads', columns='read_ratio', values='total_iops')
    sns.heatmap(pivot_iops, annot=True, fmt='.0f', cmap='plasma', 
                cbar_kws={'label': 'Total IOPS'})
    plt.title('Total IOPS vs Thread Count and Read Ratio')
    plt.xlabel('Read Ratio')
    plt.ylabel('Number of Threads')
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'iops_heatmap.png'), dpi=300)
    plt.close()
    
    # 7. Contour plot
    fig, ax = plt.subplots(figsize=(12, 8))
    
    # Prepare data for contour plot
    threads_unique = sorted(df['threads'].unique())
    ratios_unique = sorted(df['read_ratio'].unique())
    
    # Check if we have enough data points for a contour plot
    if len(threads_unique) >= 2 and len(ratios_unique) >= 2:
        X_contour, Y_contour = np.meshgrid(ratios_unique, threads_unique)
        Z_contour = pivot_data.values
        
        contour = ax.contourf(X_contour, Y_contour, Z_contour, levels=20, cmap='viridis')
        contour_lines = ax.contour(X_contour, Y_contour, Z_contour, levels=10, colors='black', alpha=0.4, linewidths=0.5)
        ax.clabel(contour_lines, inline=True, fontsize=8)
        fig.colorbar(contour, label='Total Bandwidth (MB/s)')
        ax.set_xlabel('Read Ratio')
        ax.set_ylabel('Number of Threads')
        ax.set_yscale('log')
        ax.set_title('Bandwidth Contour Plot')
    else:
        # If not enough data for contour, create a line plot instead
        if len(threads_unique) == 1:
            ax.plot(df['read_ratio'], df['total_bandwidth'], 'o-', linewidth=2, markersize=8)
            ax.set_xlabel('Read Ratio')
            ax.set_ylabel('Total Bandwidth (MB/s)')
            ax.set_title(f'Bandwidth vs Read Ratio (Threads = {threads_unique[0]})')
            ax.grid(True, alpha=0.3)
        else:
            # Single read ratio with multiple threads
            ax.plot(df['threads'], df['total_bandwidth'], 'o-', linewidth=2, markersize=8)
            ax.set_xlabel('Number of Threads')
            ax.set_ylabel('Total Bandwidth (MB/s)')
            ax.set_title(f'Bandwidth vs Thread Count (Read Ratio = {ratios_unique[0]:.2f})')
            ax.set_xscale('log')
            ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'bandwidth_contour.png'), dpi=300)
    plt.close()
    
    print(f"Figures saved to {FIGURES_DIR}/")

def main():
    """Main execution function"""
    print("CXL Double Bandwidth Benchmark Visualization")
    print("=" * 50)
    
    # Ensure directories exist
    ensure_dirs()
    
    # Check if benchmark exists
    if not os.path.exists("./double_bandwidth"):
        print("Error: double_bandwidth executable not found!")
        print("Please build it first with 'make double_bandwidth'")
        return
    
    # Check if PCM memory tool exists (only if PCM is enabled)
    if USE_PCM and PCM_MEMORY_PATH and not os.path.exists(PCM_MEMORY_PATH):
        print(f"Error: PCM memory tool not found at {PCM_MEMORY_PATH}")
        print("Please build PCM tools first")
        return
    
    # Check for sudo access (required for PCM) - only if PCM is enabled
    if USE_PCM:
        try:
            subprocess.run(["sudo", "-n", "true"], check=True, capture_output=True)
        except subprocess.CalledProcessError:
            print("Error: This script requires sudo access for PCM memory monitoring")
            print("Please run with sudo or configure passwordless sudo")
            return
    
    # Ask which test to run
    print("\nSelect test to run:")
    print("1. Test 1: Fixed thread count (1000), varying read ratios (0.05-0.95)")
    print("2. Test 2: Fixed read ratio (0.5), varying thread counts (2-1000)")
    print("3. Both tests")
    
    test_choice = input("\nEnter your choice (1/2/3): ").strip()
    
    if test_choice not in ['1', '2', '3']:
        print("Invalid choice. Exiting.")
        return
    
    tests_to_run = []
    if test_choice == '1':
        tests_to_run = [1]
    elif test_choice == '2':
        tests_to_run = [2]
    else:
        tests_to_run = [1, 2]
    
    # Run selected tests
    for test_num in tests_to_run:
        # Check if we should load existing data
        test_prefix = f'test{test_num}_final'
        existing_files = [f for f in os.listdir(RESULTS_DIR) if f.startswith(test_prefix) and f.endswith('.csv')]
        
        if existing_files and input(f"\nFound existing results for Test {test_num}. Use latest? (y/n): ").lower() == 'y':
            latest_file = sorted(existing_files)[-1]
            df = pd.read_csv(os.path.join(RESULTS_DIR, latest_file))
            print(f"Loaded {len(df)} results from {latest_file}")
        else:
            # Collect new data
            if test_num == 1:
                print(f"\nRunning Test 1: {len(TEST1_READ_RATIOS)} benchmark combinations...")
                print(f"Estimated time: {len(TEST1_READ_RATIOS) * (DURATION + 1) / 60:.1f} minutes")
            else:
                print(f"\nRunning Test 2: {len(TEST2_THREAD_NUMBERS)} benchmark combinations...")
                print(f"Estimated time: {len(TEST2_THREAD_NUMBERS) * (DURATION + 1) / 60:.1f} minutes")
            
            df = collect_data(test_num)
            
            if df.empty:
                print(f"No data collected for Test {test_num}!")
                continue
            
            # Save final results
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            results_file = os.path.join(RESULTS_DIR, f'test{test_num}_final_{timestamp}.csv')
            df.to_csv(results_file, index=False)
            print(f"Test {test_num} results saved to {results_file}")
        
        # Create figures for the test
        print(f"\nGenerating figures for Test {test_num}...")
        if test_num == 1:
            create_test1_figures(df)
        else:
            create_test2_figures(df)
        
        # Print summary statistics
        print(f"\nTest {test_num} Summary Statistics:")
        print(f"Max total bandwidth: {df['total_bandwidth'].max():.2f} MB/s")
        print(f"Best configuration: {df.loc[df['total_bandwidth'].idxmax()].to_dict()}")
        print(f"Mean bandwidth: {df['total_bandwidth'].mean():.2f} MB/s")
        
        if test_num == 1:
            # Additional stats for Test 1
            best_read_ratio = df.loc[df['total_bandwidth'].idxmax()]['read_ratio']
            print(f"Optimal read ratio: {best_read_ratio:.2f}")
        else:
            # Additional stats for Test 2
            print(f"Max bandwidth per thread: {(df['total_bandwidth'] / df['threads']).max():.2f} MB/s")
    
    print(f"\nAll figures saved to {FIGURES_DIR}/")

if __name__ == "__main__":
    main()
