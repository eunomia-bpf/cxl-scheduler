#!/usr/bin/env python3
"""Test PCM output during a live benchmark run"""

import subprocess
import time
import threading
import os
import signal

def run_pcm_for_duration(duration=10):
    """Run PCM and capture output"""
    print("Starting PCM memory monitoring...")
    
    # Run pcm-memory with CSV output
    cmd = ["sudo", "/root/cxl-scheduler/pcm/build/bin/pcm-memory", "-csv", "-silent", "1"]
    
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, 
                               text=True, preexec_fn=os.setsid)
        
        # Collect output for the specified duration
        start_time = time.time()
        output = ""
        
        while time.time() - start_time < duration:
            # Read available output
            try:
                line = proc.stdout.readline()
                if line:
                    output += line
                    print(f"PCM: {line.rstrip()}")  # Print each line as received
            except:
                pass
            time.sleep(0.1)
        
        # Terminate the process
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        proc.wait(timeout=5)
        
        print(f"\nTotal PCM output length: {len(output)} chars")
        return output
        
    except Exception as e:
        print(f"Error running PCM: {e}")
        return ""

def run_benchmark_thread():
    """Run a simple memory benchmark in parallel"""
    time.sleep(2)  # Give PCM time to start
    print("\nStarting memory benchmark...")
    
    cmd = ["./double_bandwidth", "-t", "10", "-r", "0.5", "-d", "8", "-s", "128", "-b", "1073741824", "-N", "1"]
    result = subprocess.run(cmd, capture_output=True, text=True)
    
    print("Benchmark finished")
    if result.returncode != 0:
        print(f"Benchmark error: {result.stderr}")

# Run PCM and benchmark in parallel
print("Testing PCM output during benchmark...")

# Start benchmark in a separate thread
benchmark_thread = threading.Thread(target=run_benchmark_thread)
benchmark_thread.start()

# Run PCM monitoring
pcm_output = run_pcm_for_duration(12)

# Wait for benchmark to complete
benchmark_thread.join()

# Analyze output
if pcm_output:
    lines = pcm_output.strip().split('\n')
    print(f"\nPCM output analysis:")
    print(f"Total lines: {len(lines)}")
    
    # Look for header line
    for i, line in enumerate(lines):
        if 'Date,Time' in line or 'Mem Read' in line:
            print(f"Found header at line {i}: {line[:100]}...")
            break
    
    # Show last few lines
    print("\nLast 5 lines of output:")
    for line in lines[-5:]:
        print(line[:150] + "..." if len(line) > 150 else line)
else:
    print("No PCM output captured")