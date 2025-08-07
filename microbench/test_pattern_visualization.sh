#!/bin/bash
# Test script for pattern benchmark visualization

echo "Pattern Benchmark Visualization Test"
echo "===================================="

# Check if patterns are built
if [ ! -f "./random_access_bandwidth" ] || [ ! -f "./skiplist_access_bandwidth" ] || [ ! -f "./indexed_access_bandwidth" ]; then
    echo "Building access patterns..."
    make patterns
fi

# Quick test with smaller parameters for demonstration
echo -e "\nRunning quick pattern comparison test..."
python3 pattern_benchmark_visualization.py --test pattern

echo -e "\nTest complete! Check pattern_figures/ directory for visualizations."
echo "Available figures:"
ls -la pattern_figures/

echo -e "\nTo run full benchmark suite:"
echo "  python3 pattern_benchmark_visualization.py --test all"
echo ""
echo "To run specific tests:"
echo "  python3 pattern_benchmark_visualization.py --test pattern    # Pattern comparison"
echo "  python3 pattern_benchmark_visualization.py --test skiplist   # Skip list parameters"
echo "  python3 pattern_benchmark_visualization.py --test indexed    # Indexed parameters"
echo "  python3 pattern_benchmark_visualization.py --test scaling    # Thread scaling"
echo ""
echo "To load existing results:"
echo "  python3 pattern_benchmark_visualization.py --test all --load"