#!/bin/bash

# Test script for the modified benchmark_visualization.py with PCM integration

echo "Testing PCM-integrated benchmark visualization..."

# Check if PCM memory tool exists
if [ ! -f /root/pcm/build/bin/pcm-memory ]; then
    echo "Error: PCM memory tool not found. Building PCM tools..."
    cd /root/pcm
    mkdir -p build && cd build
    cmake ..
    cmake --build . --parallel
    cd /root/cxl-scheduler/microbench
fi

# Build the benchmark if not exists
if [ ! -f ./double_bandwidth ]; then
    echo "Building double_bandwidth benchmark..."
    make double_bandwidth
fi

# Run a quick test with limited parameters
echo "Running quick test with PCM monitoring..."
echo "Testing with 4 threads and 0.5 read ratio for 5 seconds..."

# Modify the script temporarily for quick test
cat > test_config.py << EOF
import sys
sys.path.insert(0, '.')
import benchmark_visualization

# Override test parameters for quick test
benchmark_visualization.DURATION = 5
benchmark_visualization.TEST1_THREADS = 4
benchmark_visualization.TEST1_READ_RATIOS = [0.5]
benchmark_visualization.TEST2_THREAD_NUMBERS = [2, 4]
benchmark_visualization.TEST2_READ_RATIO = 0.5

# Run test
if __name__ == "__main__":
    benchmark_visualization.main()
EOF

# Run the test
sudo python3 test_config.py

# Clean up
rm -f test_config.py

echo "Test completed. Check benchmark_results/ for output and figures/ for visualizations."