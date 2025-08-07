#!/usr/bin/env python3
"""
Benchmark visualization script for different access patterns:
- Random Access
- Skip List Access
- Indexed Access
Runs benchmarks with varying read ratios and parameters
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
import argparse
import threading
import queue
import signal

# Configuration
# Test parameters for all patterns
TEST_READ_RATIOS = np.arange(0.0, 1.1, 0.1)  # 0.0 to 1.0
TEST_THREAD_COUNTS = [1, 2, 4, 8, 16, 32, 64]
TEST_DURATION = 10  # seconds per test
BLOCK_SIZE = 4096  # 4KB
BUFFER_SIZE = 2*1024*1024*1024  # 2GB

# Pattern-specific parameters
SKIP_DISTANCES = [1, 4, 16, 64, 256]  # blocks
INDEX_ENTRIES = [1000, 10000, 50000]
HOTSPOT_RATIOS = [0.1, 0.2, 0.5]

# Output directories
RESULTS_DIR = "pattern_benchmark_results"
FIGURES_DIR = "pattern_figures"

# PCM tool path
PCM_MEMORY_PATH = "/root/cxl-scheduler/pcm/build/bin/pcm-memory"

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
    
    # Parse PCM CSV output
    lines = pcm_output.strip().split('\n')
    
    # Find the header line
    header_line = None
    for i, line in enumerate(lines):
        if 'Date,Time' in line and ('Mem Read (MB/s)' in line or 'Mem Write (MB/s)' in line):
            header_line = i
            break
    
    if header_line is None:
        return metrics
    
    # Parse CSV format
    headers = lines[header_line].split(',')
    
    # Find column indices
    total_idx = None
    read_idx = None
    write_idx = None
    cxl_read_indices = []
    cxl_write_indices = []
    
    for i, header in enumerate(headers):
        header = header.strip()
        if 'Mem Read (MB/s)' in header:
            read_idx = i
        elif 'Mem Write (MB/s)' in header:
            write_idx = i
        elif 'Memory (MB/s)' in header or 'Mem (MB/s)' in header:
            total_idx = i
        # Look for CXL memory columns
        elif 'CXL.mem_' in header and 'Read' in header:
            cxl_read_indices.append(i)
        elif 'CXL.mem_' in header and 'Write' in header:
            cxl_write_indices.append(i)
    
    # Parse data lines
    for line in lines[header_line + 1:]:
        if not line.strip():
            continue
        
        values = line.split(',')
        max_idx = max(filter(lambda x: x is not None, [total_idx, read_idx, write_idx] + [0]))
        if len(values) <= max_idx:
            continue
        
        try:
            # Skip non-numeric rows
            if not any(char.isdigit() for char in line):
                continue
            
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
            
            # Parse CXL bandwidth
            current_cxl_read = 0.0
            current_cxl_write = 0.0
            
            for idx in cxl_read_indices:
                if idx < len(values):
                    value = values[idx].strip()
                    if value and value != '-' and value != '0.00':
                        try:
                            current_cxl_read += float(value)
                        except ValueError:
                            pass
            
            for idx in cxl_write_indices:
                if idx < len(values):
                    value = values[idx].strip()
                    if value and value != '-' and value != '0.00':
                        try:
                            current_cxl_write += float(value)
                        except ValueError:
                            pass
            
            # Update CXL metrics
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
                    
        except (ValueError, IndexError):
            continue
    
    # Calculate totals if not available
    if metrics['system_total_bandwidth'] == 0:
        metrics['system_total_bandwidth'] = metrics['system_read_bandwidth'] + metrics['system_write_bandwidth']
    if metrics['peak_total_bandwidth'] == 0:
        metrics['peak_total_bandwidth'] = metrics['peak_read_bandwidth'] + metrics['peak_write_bandwidth']
    
    return metrics

def run_pcm_memory(duration, output_queue):
    """Run PCM memory tool in a separate thread"""
    pcm_output = ""
    try:
        # Run pcm-memory with CSV output
        cmd = ["sudo", PCM_MEMORY_PATH, "-csv", "-silent", "1"]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, 
                               text=True, preexec_fn=os.setsid)
        
        # Collect output for the specified duration
        start_time = time.time()
        while time.time() - start_time < duration:
            line = proc.stdout.readline()
            if line:
                pcm_output += line
            time.sleep(0.1)
        
        # Terminate the process
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        proc.wait(timeout=5)
        
    except Exception as e:
        pass
    
    output_queue.put(pcm_output)

def run_random_access_benchmark(num_threads, read_ratio, numa_node=1):
    """Run random_access_bandwidth with specific parameters"""
    cmd = [
        "./random_access_bandwidth",
        "-t", str(num_threads),
        "-r", f"{read_ratio:.2f}",
        "-d", str(TEST_DURATION),
        "-s", str(BLOCK_SIZE),
        "-b", str(BUFFER_SIZE),
        "-N", str(numa_node)
    ]
    
    try:
        # Start PCM monitoring in a separate thread
        pcm_queue = queue.Queue()
        pcm_thread = threading.Thread(target=run_pcm_memory, args=(TEST_DURATION + 2, pcm_queue))
        pcm_thread.start()
        
        # Give PCM a moment to start
        time.sleep(1)
        
        # Run the benchmark
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=TEST_DURATION+30)
        
        # Wait for PCM thread to complete
        pcm_thread.join(timeout=10)
        
        if result.returncode != 0:
            print(f"Error running random access benchmark: {result.stderr}")
            return None
        
        # Get PCM output
        pcm_output = ""
        try:
            pcm_output = pcm_queue.get(timeout=1)
        except queue.Empty:
            pass
        
        # Parse benchmark output
        output = result.stdout
        metrics = parse_benchmark_output(output)
        metrics['pattern'] = 'random'
        
        # Parse PCM output for bandwidth metrics
        if pcm_output:
            pcm_metrics = parse_pcm_memory_output(pcm_output)
            # Add CXL bandwidth metrics
            metrics['cxl_read_bandwidth'] = pcm_metrics['cxl_read_bandwidth']
            metrics['cxl_write_bandwidth'] = pcm_metrics['cxl_write_bandwidth']
            metrics['cxl_total_bandwidth'] = pcm_metrics['cxl_total_bandwidth']
            metrics['system_read_bandwidth'] = pcm_metrics['system_read_bandwidth']
            metrics['system_write_bandwidth'] = pcm_metrics['system_write_bandwidth']
            metrics['system_total_bandwidth'] = pcm_metrics['system_total_bandwidth']
        else:
            # Set default values if PCM data not available
            metrics['cxl_read_bandwidth'] = 0.0
            metrics['cxl_write_bandwidth'] = 0.0
            metrics['cxl_total_bandwidth'] = 0.0
            metrics['system_read_bandwidth'] = metrics.get('total_bandwidth', 0.0)
            metrics['system_write_bandwidth'] = 0.0
            metrics['system_total_bandwidth'] = metrics.get('total_bandwidth', 0.0)
        
        return metrics
        
    except subprocess.TimeoutExpired:
        print(f"Timeout for random access: threads={num_threads}, read_ratio={read_ratio}")
        return None
    except Exception as e:
        print(f"Error: {e}")
        return None

def run_skiplist_access_benchmark(num_threads, read_ratio, skip_distance, numa_node=1):
    """Run skiplist_access_bandwidth with specific parameters"""
    cmd = [
        "./skiplist_access_bandwidth",
        "-t", str(num_threads),
        "-r", f"{read_ratio:.2f}",
        "-d", str(TEST_DURATION),
        "-s", str(BLOCK_SIZE),
        "-b", str(BUFFER_SIZE),
        "-k", str(skip_distance),
        "-N", str(numa_node)
    ]
    
    try:
        # Start PCM monitoring
        pcm_queue = queue.Queue()
        pcm_thread = threading.Thread(target=run_pcm_memory, args=(TEST_DURATION + 2, pcm_queue))
        pcm_thread.start()
        time.sleep(1)
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=TEST_DURATION+30)
        
        pcm_thread.join(timeout=10)
        
        if result.returncode != 0:
            print(f"Error running skiplist access benchmark: {result.stderr}")
            return None
        
        # Get PCM output
        pcm_output = ""
        try:
            pcm_output = pcm_queue.get(timeout=1)
        except queue.Empty:
            pass
        
        # Parse output
        output = result.stdout
        metrics = parse_benchmark_output(output)
        metrics['pattern'] = 'skiplist'
        metrics['skip_distance'] = skip_distance
        
        # Add PCM metrics
        if pcm_output:
            pcm_metrics = parse_pcm_memory_output(pcm_output)
            metrics['cxl_read_bandwidth'] = pcm_metrics['cxl_read_bandwidth']
            metrics['cxl_write_bandwidth'] = pcm_metrics['cxl_write_bandwidth']
            metrics['cxl_total_bandwidth'] = pcm_metrics['cxl_total_bandwidth']
            metrics['system_read_bandwidth'] = pcm_metrics['system_read_bandwidth']
            metrics['system_write_bandwidth'] = pcm_metrics['system_write_bandwidth']
            metrics['system_total_bandwidth'] = pcm_metrics['system_total_bandwidth']
        else:
            metrics['cxl_read_bandwidth'] = 0.0
            metrics['cxl_write_bandwidth'] = 0.0
            metrics['cxl_total_bandwidth'] = 0.0
            metrics['system_read_bandwidth'] = metrics.get('total_bandwidth', 0.0)
            metrics['system_write_bandwidth'] = 0.0
            metrics['system_total_bandwidth'] = metrics.get('total_bandwidth', 0.0)
        
        return metrics
        
    except subprocess.TimeoutExpired:
        print(f"Timeout for skiplist access: threads={num_threads}, read_ratio={read_ratio}, skip={skip_distance}")
        return None
    except Exception as e:
        print(f"Error: {e}")
        return None

def run_indexed_access_benchmark(num_threads, read_ratio, index_entries, hotspot_ratio, numa_node=1):
    """Run indexed_access_bandwidth with specific parameters"""
    cmd = [
        "./indexed_access_bandwidth",
        "-t", str(num_threads),
        "-r", f"{read_ratio:.2f}",
        "-d", str(TEST_DURATION),
        "-s", str(BLOCK_SIZE),
        "-b", str(BUFFER_SIZE),
        "-i", str(index_entries),
        "-H", f"{hotspot_ratio:.2f}",
        "-N", str(numa_node)
    ]
    
    try:
        # Start PCM monitoring
        pcm_queue = queue.Queue()
        pcm_thread = threading.Thread(target=run_pcm_memory, args=(TEST_DURATION + 2, pcm_queue))
        pcm_thread.start()
        time.sleep(1)
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=TEST_DURATION+30)
        
        pcm_thread.join(timeout=10)
        
        if result.returncode != 0:
            print(f"Error running indexed access benchmark: {result.stderr}")
            return None
        
        # Get PCM output
        pcm_output = ""
        try:
            pcm_output = pcm_queue.get(timeout=1)
        except queue.Empty:
            pass
        
        # Parse output
        output = result.stdout
        metrics = parse_benchmark_output(output)
        metrics['pattern'] = 'indexed'
        metrics['index_entries'] = index_entries
        metrics['hotspot_ratio'] = hotspot_ratio
        
        # Extract cache hit rate
        cache_match = re.search(r'Overall cache hit rate: ([\d.]+)%', output)
        if cache_match:
            metrics['cache_hit_rate'] = float(cache_match.group(1))
        
        # Add PCM metrics
        if pcm_output:
            pcm_metrics = parse_pcm_memory_output(pcm_output)
            metrics['cxl_read_bandwidth'] = pcm_metrics['cxl_read_bandwidth']
            metrics['cxl_write_bandwidth'] = pcm_metrics['cxl_write_bandwidth']
            metrics['cxl_total_bandwidth'] = pcm_metrics['cxl_total_bandwidth']
            metrics['system_read_bandwidth'] = pcm_metrics['system_read_bandwidth']
            metrics['system_write_bandwidth'] = pcm_metrics['system_write_bandwidth']
            metrics['system_total_bandwidth'] = pcm_metrics['system_total_bandwidth']
        else:
            metrics['cxl_read_bandwidth'] = 0.0
            metrics['cxl_write_bandwidth'] = 0.0
            metrics['cxl_total_bandwidth'] = 0.0
            metrics['system_read_bandwidth'] = metrics.get('total_bandwidth', 0.0)
            metrics['system_write_bandwidth'] = 0.0
            metrics['system_total_bandwidth'] = metrics.get('total_bandwidth', 0.0)
        
        return metrics
        
    except subprocess.TimeoutExpired:
        print(f"Timeout for indexed access: threads={num_threads}, read_ratio={read_ratio}")
        return None
    except Exception as e:
        print(f"Error: {e}")
        return None

def parse_benchmark_output(output):
    """Parse common metrics from benchmark output"""
    metrics = {}
    
    # Extract metrics using regex
    patterns = {
        'total_bandwidth': r'Total bandwidth: ([\d.]+) MB/s',
        'total_iops': r'Total IOPS: ([\d.e+]+)',
        'total_operations': r'Total operations: (\d+)',
        'total_reads': r'Total reads: (\d+)',
        'total_writes': r'Total writes: (\d+)',
        'actual_read_ratio': r'Total reads: \d+ \(([\d.]+)%\)',
        'actual_duration': r'Actual duration: ([\d.]+) seconds'
    }
    
    for key, pattern in patterns.items():
        match = re.search(pattern, output)
        if match:
            if key == 'actual_read_ratio':
                metrics[key] = float(match.group(1)) / 100.0
            elif key == 'total_iops':
                # Handle scientific notation
                metrics[key] = float(match.group(1))
            else:
                metrics[key] = float(match.group(1)) if '.' in match.group(1) else int(match.group(1))
        else:
            metrics[key] = 0
    
    return metrics

def collect_pattern_comparison_data():
    """Run benchmarks comparing all three patterns with varying read ratios"""
    results = []
    
    print("\n=== Pattern Comparison Test ===")
    print(f"Threads: {TEST_THREAD_COUNTS[3]}")  # Use 8 threads
    print(f"Read ratios: {len(TEST_READ_RATIOS)}")
    
    num_threads = TEST_THREAD_COUNTS[3]  # 8 threads
    total_runs = len(TEST_READ_RATIOS) * 3  # 3 patterns
    
    with tqdm(total=total_runs, desc="Running pattern comparison") as pbar:
        for read_ratio in TEST_READ_RATIOS:
            # Random access
            pbar.set_description(f"Random access, read ratio: {read_ratio:.2f}")
            metrics = run_random_access_benchmark(num_threads, read_ratio)
            if metrics:
                result = {
                    'threads': num_threads,
                    'read_ratio': read_ratio,
                    **metrics
                }
                results.append(result)
            pbar.update(1)
            time.sleep(1)
            
            # Skip list access (use medium skip distance)
            pbar.set_description(f"Skip list access, read ratio: {read_ratio:.2f}")
            metrics = run_skiplist_access_benchmark(num_threads, read_ratio, 16)
            if metrics:
                result = {
                    'threads': num_threads,
                    'read_ratio': read_ratio,
                    **metrics
                }
                results.append(result)
            pbar.update(1)
            time.sleep(1)
            
            # Indexed access (use medium parameters)
            pbar.set_description(f"Indexed access, read ratio: {read_ratio:.2f}")
            metrics = run_indexed_access_benchmark(num_threads, read_ratio, 10000, 0.2)
            if metrics:
                result = {
                    'threads': num_threads,
                    'read_ratio': read_ratio,
                    **metrics
                }
                results.append(result)
            pbar.update(1)
            time.sleep(1)
    
    return pd.DataFrame(results)

def collect_skiplist_parameter_study():
    """Study effect of skip distance on performance"""
    results = []
    
    print("\n=== Skip List Parameter Study ===")
    print(f"Skip distances: {SKIP_DISTANCES}")
    print(f"Read ratios: {[0.0, 0.5, 1.0]}")
    
    num_threads = 8
    read_ratios = [0.0, 0.5, 1.0]
    total_runs = len(SKIP_DISTANCES) * len(read_ratios)
    
    with tqdm(total=total_runs, desc="Skip distance study") as pbar:
        for skip_dist in SKIP_DISTANCES:
            for read_ratio in read_ratios:
                pbar.set_description(f"Skip: {skip_dist}, read ratio: {read_ratio:.2f}")
                metrics = run_skiplist_access_benchmark(num_threads, read_ratio, skip_dist)
                if metrics:
                    result = {
                        'threads': num_threads,
                        'read_ratio': read_ratio,
                        **metrics
                    }
                    results.append(result)
                pbar.update(1)
                time.sleep(1)
    
    return pd.DataFrame(results)

def collect_indexed_parameter_study():
    """Study effect of index parameters on performance"""
    results = []
    
    print("\n=== Indexed Access Parameter Study ===")
    print(f"Index entries: {INDEX_ENTRIES}")
    print(f"Hotspot ratios: {HOTSPOT_RATIOS}")
    
    num_threads = 8
    read_ratio = 0.8  # 80% reads
    total_runs = len(INDEX_ENTRIES) * len(HOTSPOT_RATIOS)
    
    with tqdm(total=total_runs, desc="Indexed parameter study") as pbar:
        for entries in INDEX_ENTRIES:
            for hotspot in HOTSPOT_RATIOS:
                pbar.set_description(f"Entries: {entries}, hotspot: {hotspot:.1f}")
                metrics = run_indexed_access_benchmark(num_threads, read_ratio, entries, hotspot)
                if metrics:
                    result = {
                        'threads': num_threads,
                        'read_ratio': read_ratio,
                        **metrics
                    }
                    results.append(result)
                pbar.update(1)
                time.sleep(1)
    
    return pd.DataFrame(results)

def collect_thread_scaling_data():
    """Study thread scaling for all patterns"""
    results = []
    
    print("\n=== Thread Scaling Study ===")
    print(f"Thread counts: {TEST_THREAD_COUNTS}")
    print(f"Patterns: random, skiplist, indexed")
    
    read_ratio = 0.8  # 80% reads
    total_runs = len(TEST_THREAD_COUNTS) * 3
    
    with tqdm(total=total_runs, desc="Thread scaling study") as pbar:
        for num_threads in TEST_THREAD_COUNTS:
            # Random access
            pbar.set_description(f"Random, threads: {num_threads}")
            metrics = run_random_access_benchmark(num_threads, read_ratio)
            if metrics:
                result = {
                    'threads': num_threads,
                    'read_ratio': read_ratio,
                    **metrics
                }
                results.append(result)
            pbar.update(1)
            
            # Skip list
            pbar.set_description(f"Skip list, threads: {num_threads}")
            metrics = run_skiplist_access_benchmark(num_threads, read_ratio, 16)
            if metrics:
                result = {
                    'threads': num_threads,
                    'read_ratio': read_ratio,
                    **metrics
                }
                results.append(result)
            pbar.update(1)
            
            # Indexed
            pbar.set_description(f"Indexed, threads: {num_threads}")
            metrics = run_indexed_access_benchmark(num_threads, read_ratio, 10000, 0.2)
            if metrics:
                result = {
                    'threads': num_threads,
                    'read_ratio': read_ratio,
                    **metrics
                }
                results.append(result)
            pbar.update(1)
            time.sleep(1)
    
    return pd.DataFrame(results)

def create_pattern_comparison_figures(df):
    """Create figures comparing the three access patterns"""
    
    # Set style
    sns.set_style("whitegrid")
    plt.rcParams['figure.figsize'] = (12, 8)
    plt.rcParams['font.size'] = 12
    
    # Check if CXL columns exist
    has_cxl = 'cxl_total_bandwidth' in df.columns
    
    # 1. CXL Bandwidth vs Read Ratio for all patterns
    fig, ax = plt.subplots(figsize=(12, 8))
    for pattern in df['pattern'].unique():
        pattern_data = df[df['pattern'] == pattern]
        if has_cxl:
            ax.plot(pattern_data['read_ratio'], pattern_data['cxl_total_bandwidth'], 
                    'o-', linewidth=2, markersize=8, label=f'{pattern.capitalize()} (CXL)')
        else:
            ax.plot(pattern_data['read_ratio'], pattern_data['total_bandwidth'], 
                    'o-', linewidth=2, markersize=8, label=pattern.capitalize())
    
    ax.set_xlabel('Read Ratio')
    ax.set_ylabel('CXL Bandwidth (MB/s)' if has_cxl else 'Total Bandwidth (MB/s)')
    ax.set_title('CXL Memory Bandwidth vs Read Ratio - Pattern Comparison' if has_cxl else 'Bandwidth vs Read Ratio - Pattern Comparison')
    ax.grid(True, alpha=0.3)
    ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'pattern_cxl_bandwidth_comparison.png' if has_cxl else 'pattern_bandwidth_comparison.png'), dpi=300)
    plt.close()
    
    # 2. IOPS comparison
    fig, ax = plt.subplots(figsize=(12, 8))
    for pattern in df['pattern'].unique():
        pattern_data = df[df['pattern'] == pattern]
        ax.plot(pattern_data['read_ratio'], pattern_data['total_iops'], 
                'o-', linewidth=2, markersize=8, label=pattern.capitalize())
    
    ax.set_xlabel('Read Ratio')
    ax.set_ylabel('Total IOPS')
    ax.set_title('IOPS vs Read Ratio - Pattern Comparison')
    ax.grid(True, alpha=0.3)
    ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'pattern_iops_comparison.png'), dpi=300)
    plt.close()
    
    # 3. Pattern efficiency heatmap
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 6))
    
    # Bandwidth heatmap
    if has_cxl:
        pivot_bw = df.pivot(index='pattern', columns='read_ratio', values='cxl_total_bandwidth')
        sns.heatmap(pivot_bw, annot=True, fmt='.0f', cmap='YlOrRd', 
                    cbar_kws={'label': 'CXL Bandwidth (MB/s)'}, ax=ax1)
        ax1.set_title('CXL Bandwidth Heatmap by Pattern and Read Ratio')
    else:
        pivot_bw = df.pivot(index='pattern', columns='read_ratio', values='total_bandwidth')
        sns.heatmap(pivot_bw, annot=True, fmt='.0f', cmap='YlOrRd', 
                    cbar_kws={'label': 'Total Bandwidth (MB/s)'}, ax=ax1)
        ax1.set_title('Bandwidth Heatmap by Pattern and Read Ratio')
    ax1.set_ylabel('Access Pattern')
    
    # IOPS heatmap
    pivot_iops = df.pivot(index='pattern', columns='read_ratio', values='total_iops')
    sns.heatmap(pivot_iops, annot=True, fmt='.0e', cmap='viridis', 
                cbar_kws={'label': 'Total IOPS'}, ax=ax2)
    ax2.set_title('IOPS Heatmap by Pattern and Read Ratio')
    ax2.set_ylabel('Access Pattern')
    
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'pattern_performance_heatmaps.png'), dpi=300)
    plt.close()
    
    # 4. Normalized performance comparison
    fig, ax = plt.subplots(figsize=(12, 8))
    
    # Normalize by sequential (double_bandwidth) performance if available
    # Otherwise normalize by max performance in each read ratio
    for read_ratio in df['read_ratio'].unique():
        ratio_data = df[df['read_ratio'] == read_ratio]
        max_bw = ratio_data['total_bandwidth'].max()
        
        for pattern in df['pattern'].unique():
            pattern_data = ratio_data[ratio_data['pattern'] == pattern]
            if not pattern_data.empty:
                normalized_bw = pattern_data['total_bandwidth'].values[0] / max_bw
                ax.scatter(read_ratio, normalized_bw, s=100, label=f'{pattern}' if read_ratio == 0.0 else "")
    
    ax.set_xlabel('Read Ratio')
    ax.set_ylabel('Normalized Bandwidth (relative to best)')
    ax.set_title('Normalized Performance Comparison')
    ax.grid(True, alpha=0.3)
    ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'pattern_normalized_performance.png'), dpi=300)
    plt.close()
    
    # 5. CXL vs System bandwidth comparison (if CXL data available)
    if has_cxl:
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 10), sharex=True)
        
        for pattern in df['pattern'].unique():
            pattern_data = df[df['pattern'] == pattern]
            
            # System bandwidth
            ax1.plot(pattern_data['read_ratio'], pattern_data['system_total_bandwidth'], 
                    'o-', linewidth=2, markersize=8, label=f'{pattern.capitalize()} (System)')
            
            # CXL bandwidth
            ax2.plot(pattern_data['read_ratio'], pattern_data['cxl_total_bandwidth'], 
                    's-', linewidth=2, markersize=8, label=f'{pattern.capitalize()} (CXL)')
        
        ax1.set_ylabel('System Bandwidth (MB/s)')
        ax1.set_title('System vs CXL Memory Bandwidth by Access Pattern')
        ax1.grid(True, alpha=0.3)
        ax1.legend()
        
        ax2.set_xlabel('Read Ratio')
        ax2.set_ylabel('CXL Bandwidth (MB/s)')
        ax2.grid(True, alpha=0.3)
        ax2.legend()
        
        plt.tight_layout()
        plt.savefig(os.path.join(FIGURES_DIR, 'pattern_cxl_vs_system_comparison.png'), dpi=300)
        plt.close()

def create_skiplist_parameter_figures(df):
    """Create figures for skip list parameter study"""
    
    # Set style
    sns.set_style("whitegrid")
    plt.rcParams['figure.figsize'] = (12, 8)
    plt.rcParams['font.size'] = 12
    
    # 1. Bandwidth vs skip distance
    fig, ax = plt.subplots(figsize=(12, 8))
    for read_ratio in df['read_ratio'].unique():
        ratio_data = df[df['read_ratio'] == read_ratio]
        ax.plot(ratio_data['skip_distance'], ratio_data['total_bandwidth'], 
                'o-', linewidth=2, markersize=8, 
                label=f'Read ratio: {read_ratio:.1f}')
    
    ax.set_xlabel('Skip Distance (blocks)')
    ax.set_ylabel('Total Bandwidth (MB/s)')
    ax.set_title('Skip List Performance vs Skip Distance')
    ax.set_xscale('log')
    ax.grid(True, alpha=0.3)
    ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'skiplist_distance_bandwidth.png'), dpi=300)
    plt.close()
    
    # 2. IOPS vs skip distance
    fig, ax = plt.subplots(figsize=(12, 8))
    for read_ratio in df['read_ratio'].unique():
        ratio_data = df[df['read_ratio'] == read_ratio]
        ax.plot(ratio_data['skip_distance'], ratio_data['total_iops'], 
                'o-', linewidth=2, markersize=8, 
                label=f'Read ratio: {read_ratio:.1f}')
    
    ax.set_xlabel('Skip Distance (blocks)')
    ax.set_ylabel('Total IOPS')
    ax.set_title('Skip List IOPS vs Skip Distance')
    ax.set_xscale('log')
    ax.grid(True, alpha=0.3)
    ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'skiplist_distance_iops.png'), dpi=300)
    plt.close()

def create_indexed_parameter_figures(df):
    """Create figures for indexed access parameter study"""
    
    # Set style
    sns.set_style("whitegrid")
    plt.rcParams['figure.figsize'] = (12, 8)
    plt.rcParams['font.size'] = 12
    
    # 1. Effect of index entries and hotspot ratio on bandwidth
    fig, ax = plt.subplots(figsize=(12, 8))
    for entries in df['index_entries'].unique():
        entries_data = df[df['index_entries'] == entries]
        ax.plot(entries_data['hotspot_ratio'], entries_data['total_bandwidth'], 
                'o-', linewidth=2, markersize=8, 
                label=f'{entries} entries')
    
    ax.set_xlabel('Hotspot Ratio')
    ax.set_ylabel('Total Bandwidth (MB/s)')
    ax.set_title('Indexed Access Performance vs Hotspot Ratio')
    ax.grid(True, alpha=0.3)
    ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'indexed_hotspot_bandwidth.png'), dpi=300)
    plt.close()
    
    # 2. Cache hit rate analysis
    if 'cache_hit_rate' in df.columns:
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 6))
        
        # Cache hit rate vs hotspot ratio
        for entries in df['index_entries'].unique():
            entries_data = df[df['index_entries'] == entries]
            ax1.plot(entries_data['hotspot_ratio'], entries_data['cache_hit_rate'], 
                    'o-', linewidth=2, markersize=8, 
                    label=f'{entries} entries')
        
        ax1.set_xlabel('Hotspot Ratio')
        ax1.set_ylabel('Cache Hit Rate (%)')
        ax1.set_title('Cache Hit Rate vs Hotspot Ratio')
        ax1.grid(True, alpha=0.3)
        ax1.legend()
        
        # Bandwidth vs cache hit rate
        ax2.scatter(df['cache_hit_rate'], df['total_bandwidth'], 
                   c=df['hotspot_ratio'], s=100, cmap='viridis')
        ax2.set_xlabel('Cache Hit Rate (%)')
        ax2.set_ylabel('Total Bandwidth (MB/s)')
        ax2.set_title('Bandwidth vs Cache Hit Rate')
        ax2.grid(True, alpha=0.3)
        
        # Add colorbar
        cbar = plt.colorbar(ax2.collections[0], ax=ax2)
        cbar.set_label('Hotspot Ratio')
        
        plt.tight_layout()
        plt.savefig(os.path.join(FIGURES_DIR, 'indexed_cache_analysis.png'), dpi=300)
        plt.close()
    
    # 3. 3D surface plot
    fig = plt.figure(figsize=(14, 10))
    ax = fig.add_subplot(111, projection='3d')
    
    # Prepare data for 3D plot
    entries_unique = sorted(df['index_entries'].unique())
    hotspot_unique = sorted(df['hotspot_ratio'].unique())
    X, Y = np.meshgrid(hotspot_unique, entries_unique)
    
    # Create Z values (bandwidth)
    Z = np.zeros_like(X)
    for i, entries in enumerate(entries_unique):
        for j, hotspot in enumerate(hotspot_unique):
            data_point = df[(df['index_entries'] == entries) & 
                           (df['hotspot_ratio'] == hotspot)]
            if not data_point.empty:
                Z[i, j] = data_point['total_bandwidth'].values[0]
    
    surf = ax.plot_surface(X, Y, Z, cmap='viridis', alpha=0.8)
    ax.set_xlabel('Hotspot Ratio')
    ax.set_ylabel('Index Entries')
    ax.set_zlabel('Total Bandwidth (MB/s)')
    ax.set_title('Indexed Access Performance Surface')
    fig.colorbar(surf)
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'indexed_3d_surface.png'), dpi=300)
    plt.close()

def create_thread_scaling_figures(df):
    """Create figures for thread scaling analysis"""
    
    # Set style
    sns.set_style("whitegrid")
    plt.rcParams['figure.figsize'] = (12, 8)
    plt.rcParams['font.size'] = 12
    
    # Check if CXL columns exist
    has_cxl = 'cxl_total_bandwidth' in df.columns
    
    # 1. Thread scaling for all patterns
    fig, ax = plt.subplots(figsize=(12, 8))
    for pattern in df['pattern'].unique():
        pattern_data = df[df['pattern'] == pattern]
        if has_cxl:
            ax.plot(pattern_data['threads'], pattern_data['cxl_total_bandwidth'], 
                    'o-', linewidth=2, markersize=8, label=f'{pattern.capitalize()} (CXL)')
        else:
            ax.plot(pattern_data['threads'], pattern_data['total_bandwidth'], 
                    'o-', linewidth=2, markersize=8, label=pattern.capitalize())
    
    ax.set_xlabel('Number of Threads')
    ax.set_ylabel('CXL Bandwidth (MB/s)' if has_cxl else 'Total Bandwidth (MB/s)')
    ax.set_title('CXL Memory Thread Scaling - All Patterns' if has_cxl else 'Thread Scaling Comparison - All Patterns')
    ax.set_xscale('log')
    ax.grid(True, alpha=0.3)
    ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'thread_scaling_cxl_bandwidth.png' if has_cxl else 'thread_scaling_bandwidth.png'), dpi=300)
    plt.close()
    
    # 2. Efficiency (bandwidth per thread)
    fig, ax = plt.subplots(figsize=(12, 8))
    for pattern in df['pattern'].unique():
        pattern_data = df[df['pattern'] == pattern].copy()
        if has_cxl:
            pattern_data['bandwidth_per_thread'] = pattern_data['cxl_total_bandwidth'] / pattern_data['threads']
        else:
            pattern_data['bandwidth_per_thread'] = pattern_data['total_bandwidth'] / pattern_data['threads']
        ax.plot(pattern_data['threads'], pattern_data['bandwidth_per_thread'], 
                'o-', linewidth=2, markersize=8, label=pattern.capitalize())
    
    ax.set_xlabel('Number of Threads')
    ax.set_ylabel('CXL Bandwidth per Thread (MB/s)' if has_cxl else 'Bandwidth per Thread (MB/s)')
    ax.set_title('CXL Memory Thread Efficiency - All Patterns' if has_cxl else 'Thread Efficiency - All Patterns')
    ax.set_xscale('log')
    ax.grid(True, alpha=0.3)
    ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'thread_scaling_cxl_efficiency.png' if has_cxl else 'thread_scaling_efficiency.png'), dpi=300)
    plt.close()
    
    # 3. Scalability analysis
    fig, ax = plt.subplots(figsize=(12, 8))
    for pattern in df['pattern'].unique():
        pattern_data = df[df['pattern'] == pattern].copy()
        # Normalize by single thread performance
        if has_cxl:
            single_thread_bw = pattern_data[pattern_data['threads'] == 1]['cxl_total_bandwidth'].values
            if len(single_thread_bw) > 0:
                pattern_data['speedup'] = pattern_data['cxl_total_bandwidth'] / single_thread_bw[0]
        else:
            single_thread_bw = pattern_data[pattern_data['threads'] == 1]['total_bandwidth'].values
            if len(single_thread_bw) > 0:
                pattern_data['speedup'] = pattern_data['total_bandwidth'] / single_thread_bw[0]
        
        if 'speedup' in pattern_data.columns:
            pattern_data['ideal_speedup'] = pattern_data['threads']
            ax.plot(pattern_data['threads'], pattern_data['speedup'], 
                    'o-', linewidth=2, markersize=8, label=f'{pattern.capitalize()} (actual)')
    
    # Add ideal scaling line
    threads = sorted(df['threads'].unique())
    ax.plot(threads, threads, '--', linewidth=2, alpha=0.7, color='gray', label='Ideal linear scaling')
    
    ax.set_xlabel('Number of Threads')
    ax.set_ylabel('Speedup')
    ax.set_title('Scalability Analysis - All Patterns')
    ax.set_xscale('log')
    ax.set_yscale('log')
    ax.grid(True, alpha=0.3)
    ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, 'thread_scaling_speedup.png'), dpi=300)
    plt.close()

def main():
    """Main execution function"""
    parser = argparse.ArgumentParser(description='Pattern Benchmark Visualization')
    parser.add_argument('--test', choices=['pattern', 'skiplist', 'indexed', 'scaling', 'all'], 
                       default='all', help='Which test to run')
    parser.add_argument('--load', action='store_true', help='Load existing results instead of running benchmarks')
    args = parser.parse_args()
    
    print("Access Pattern Benchmark Visualization")
    print("=" * 50)
    
    # Ensure directories exist
    ensure_dirs()
    
    # Check if benchmarks exist
    required_binaries = ['random_access_bandwidth', 'skiplist_access_bandwidth', 'indexed_access_bandwidth']
    missing = [b for b in required_binaries if not os.path.exists(f'./{b}')]
    if missing:
        print(f"Error: Missing executables: {missing}")
        print("Please build them first with 'make patterns'")
        return
    
    tests_to_run = []
    if args.test == 'all':
        tests_to_run = ['pattern', 'skiplist', 'indexed', 'scaling']
    else:
        tests_to_run = [args.test]
    
    # Run selected tests
    for test in tests_to_run:
        print(f"\nRunning {test} test...")
        
        if test == 'pattern':
            # Pattern comparison test
            if args.load and os.path.exists(os.path.join(RESULTS_DIR, 'pattern_comparison.csv')):
                df = pd.read_csv(os.path.join(RESULTS_DIR, 'pattern_comparison.csv'))
                print(f"Loaded {len(df)} results from file")
            else:
                df = collect_pattern_comparison_data()
                df.to_csv(os.path.join(RESULTS_DIR, 'pattern_comparison.csv'), index=False)
            
            create_pattern_comparison_figures(df)
            
        elif test == 'skiplist':
            # Skip list parameter study
            if args.load and os.path.exists(os.path.join(RESULTS_DIR, 'skiplist_parameters.csv')):
                df = pd.read_csv(os.path.join(RESULTS_DIR, 'skiplist_parameters.csv'))
                print(f"Loaded {len(df)} results from file")
            else:
                df = collect_skiplist_parameter_study()
                df.to_csv(os.path.join(RESULTS_DIR, 'skiplist_parameters.csv'), index=False)
            
            create_skiplist_parameter_figures(df)
            
        elif test == 'indexed':
            # Indexed access parameter study
            if args.load and os.path.exists(os.path.join(RESULTS_DIR, 'indexed_parameters.csv')):
                df = pd.read_csv(os.path.join(RESULTS_DIR, 'indexed_parameters.csv'))
                print(f"Loaded {len(df)} results from file")
            else:
                df = collect_indexed_parameter_study()
                df.to_csv(os.path.join(RESULTS_DIR, 'indexed_parameters.csv'), index=False)
            
            create_indexed_parameter_figures(df)
            
        elif test == 'scaling':
            # Thread scaling study
            if args.load and os.path.exists(os.path.join(RESULTS_DIR, 'thread_scaling.csv')):
                df = pd.read_csv(os.path.join(RESULTS_DIR, 'thread_scaling.csv'))
                print(f"Loaded {len(df)} results from file")
            else:
                df = collect_thread_scaling_data()
                df.to_csv(os.path.join(RESULTS_DIR, 'thread_scaling.csv'), index=False)
            
            create_thread_scaling_figures(df)
        
        # Print summary statistics
        if not df.empty:
            print(f"\n{test.capitalize()} Test Summary:")
            print(f"Max bandwidth: {df['total_bandwidth'].max():.2f} MB/s")
            print(f"Max IOPS: {df['total_iops'].max():.2e}")
            if test == 'pattern':
                for pattern in df['pattern'].unique():
                    pattern_max = df[df['pattern'] == pattern]['total_bandwidth'].max()
                    print(f"  {pattern}: {pattern_max:.2f} MB/s")
    
    print(f"\nAll figures saved to {FIGURES_DIR}/")
    print("\nVisualization complete!")

if __name__ == "__main__":
    main()