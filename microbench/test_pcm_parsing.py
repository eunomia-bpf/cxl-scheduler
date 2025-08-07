#!/usr/bin/env python3
"""Test PCM parsing with sample output"""

import re

# Sample PCM output from your debug log
sample_pcm_output = """,,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,SKT0,System,System,System
Date,Time,Ch0Read,Ch0Write,Ch1Read,Ch1Write,Ch2Read,Ch2Write,Ch3Read,Ch3Write,Ch4Read,Ch4Write,Ch5Read,Ch5Write,Ch6Read,Ch6Write,Ch7Read,Ch7Write,Mem Read (MB/s),Mem Write (MB/s),NM hit rate,NM hits (M/s),NM misses (M/s),NM miss Bw (MB/s),Mem
2025-07-28,02:20:30,5000.1,2500.2,4800.5,2400.3,5100.0,2550.0,4900.0,2450.0,5200.0,2600.0,5050.0,2525.0,4950.0,2475.0,5000.0,2500.0,40000.0,20000.0,0.95,100.0,5.0,320.0,60000.0
2025-07-28,02:20:31,5100.0,2550.0,4900.0,2450.0,5200.0,2600.0,5000.0,2500.0,5300.0,2650.0,5150.0,2575.0,5050.0,2525.0,5100.0,2550.0,41000.0,20500.0,0.95,102.0,5.1,326.4,61500.0
2025-07-28,02:20:32,5200.0,2600.0,5000.0,2500.0,5300.0,2650.0,5100.0,2550.0,5400.0,2700.0,5250.0,2625.0,5150.0,2575.0,5200.0,2600.0,42000.0,21000.0,0.95,104.0,5.2,332.8,63000.0"""

def parse_pcm_memory_output(pcm_output):
    """Parse PCM memory output to extract bandwidth metrics"""
    metrics = {
        'system_read_bandwidth': 0.0,
        'system_write_bandwidth': 0.0,
        'system_total_bandwidth': 0.0,
        'peak_read_bandwidth': 0.0,
        'peak_write_bandwidth': 0.0,
        'peak_total_bandwidth': 0.0
    }
    
    print(f"DEBUG: parse_pcm_memory_output called with {len(pcm_output)} chars")
    
    # Parse PCM CSV output
    lines = pcm_output.strip().split('\n')
    print(f"DEBUG: Found {len(lines)} lines in PCM output")
    
    # Print first few lines for debugging
    for i, line in enumerate(lines[:5]):
        print(f"DEBUG: Line {i}: {line[:100]}...")
    
    # Find the header line - look for the one with "Date,Time" and bandwidth columns
    header_line = None
    for i, line in enumerate(lines):
        if 'Date,Time' in line and ('Mem Read (MB/s)' in line or 'Mem Write (MB/s)' in line):
            header_line = i
            print(f"DEBUG: Found header line at index {i}: {line[:200]}...")
            break
    
    if header_line is None:
        print("DEBUG: No header line found in PCM output")
        return metrics
    
    # Parse CSV format
    headers = lines[header_line].split(',')
    print(f"DEBUG: Headers count: {len(headers)}")
    print(f"DEBUG: Headers: {headers}")
    
    # Find column indices - look for the actual column names in PCM output
    total_idx = None
    read_idx = None
    write_idx = None
    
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
    
    print(f"DEBUG: Column indices - read: {read_idx}, write: {write_idx}, total: {total_idx}")
    
    # Parse data lines
    data_lines_parsed = 0
    for line_num, line in enumerate(lines[header_line + 1:]):
        if not line.strip():
            continue
        
        values = line.split(',')
        print(f"DEBUG: Data line {line_num}: {len(values)} values")
        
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
                print(f"DEBUG: Read value at index {read_idx}: '{value}'")
                if value and value != '-':
                    current_read = float(value)
                    if current_read > metrics['peak_read_bandwidth']:
                        metrics['peak_read_bandwidth'] = current_read
                        metrics['system_read_bandwidth'] = current_read
            
            if write_idx is not None and write_idx < len(values):
                value = values[write_idx].strip()
                print(f"DEBUG: Write value at index {write_idx}: '{value}'")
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
                    
        except (ValueError, IndexError) as e:
            print(f"DEBUG: Error parsing line {line_num}: {e}")
            continue
    
    print(f"DEBUG: Parsed {data_lines_parsed} data lines")
    
    # If we still don't have total bandwidth, calculate it
    if metrics['system_total_bandwidth'] == 0:
        metrics['system_total_bandwidth'] = metrics['system_read_bandwidth'] + metrics['system_write_bandwidth']
        metrics['peak_total_bandwidth'] = metrics['peak_read_bandwidth'] + metrics['peak_write_bandwidth']
    
    print(f"DEBUG: Final metrics - Read: {metrics['system_read_bandwidth']:.2f}, Write: {metrics['system_write_bandwidth']:.2f}, Total: {metrics['system_total_bandwidth']:.2f}")
    
    return metrics

# Test with sample output
print("Testing PCM parsing with sample output:")
metrics = parse_pcm_memory_output(sample_pcm_output)
print("\nFinal results:")
for key, value in metrics.items():
    print(f"{key}: {value}")