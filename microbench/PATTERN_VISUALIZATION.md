# Pattern Benchmark Visualization

This document describes the visualization capabilities for the three access pattern benchmarks.

## Overview

The `pattern_benchmark_visualization.py` script provides comprehensive performance analysis and visualization for:
- Random Access Pattern
- Skip List Access Pattern
- Indexed Access Pattern

## Features

### 1. Pattern Comparison Test
Compares all three patterns across different read/write ratios:
- Bandwidth vs Read Ratio comparison
- IOPS comparison
- Performance heatmaps
- Normalized performance analysis

### 2. Skip List Parameter Study
Analyzes the effect of skip distance on performance:
- Bandwidth vs skip distance for different read ratios
- IOPS vs skip distance
- Optimal skip distance identification

### 3. Indexed Access Parameter Study
Studies the impact of index size and hotspot distribution:
- Effect of index entries on performance
- Hotspot ratio impact
- Cache hit rate analysis
- 3D performance surface visualization

### 4. Thread Scaling Analysis
Evaluates scalability across all patterns:
- Thread scaling comparison
- Per-thread efficiency
- Speedup analysis vs ideal scaling

## Usage

### Quick Test
```bash
./test_pattern_visualization.sh
```

### Full Benchmark Suite
```bash
python3 pattern_benchmark_visualization.py --test all
```

### Individual Tests
```bash
# Pattern comparison with varying read/write ratios
python3 pattern_benchmark_visualization.py --test pattern

# Skip list parameter study
python3 pattern_benchmark_visualization.py --test skiplist

# Indexed access parameter study  
python3 pattern_benchmark_visualization.py --test indexed

# Thread scaling analysis
python3 pattern_benchmark_visualization.py --test scaling
```

### Load Existing Results
```bash
# Skip benchmarking and load from saved CSV files
python3 pattern_benchmark_visualization.py --test all --load
```

## Output

### Results Directory: `pattern_benchmark_results/`
- `pattern_comparison.csv` - Pattern comparison data
- `skiplist_parameters.csv` - Skip list parameter study data
- `indexed_parameters.csv` - Indexed access parameter data
- `thread_scaling.csv` - Thread scaling data

### Figures Directory: `pattern_figures/`

#### Pattern Comparison Figures:
- `pattern_bandwidth_comparison.png` - Bandwidth vs read ratio for all patterns
- `pattern_iops_comparison.png` - IOPS comparison
- `pattern_performance_heatmaps.png` - Dual heatmaps for bandwidth and IOPS
- `pattern_normalized_performance.png` - Normalized performance comparison

#### Skip List Figures:
- `skiplist_distance_bandwidth.png` - Bandwidth vs skip distance
- `skiplist_distance_iops.png` - IOPS vs skip distance

#### Indexed Access Figures:
- `indexed_hotspot_bandwidth.png` - Bandwidth vs hotspot ratio
- `indexed_cache_analysis.png` - Cache hit rate analysis
- `indexed_3d_surface.png` - 3D performance surface

#### Thread Scaling Figures:
- `thread_scaling_bandwidth.png` - Bandwidth scaling comparison
- `thread_scaling_efficiency.png` - Per-thread efficiency
- `thread_scaling_speedup.png` - Speedup vs ideal scaling

## Customization

### Modify Test Parameters
Edit these constants in `pattern_benchmark_visualization.py`:
```python
TEST_READ_RATIOS = np.arange(0.0, 1.1, 0.1)  # Read ratio range
TEST_THREAD_COUNTS = [1, 2, 4, 8, 16, 32, 64]  # Thread counts
TEST_DURATION = 10  # Test duration in seconds
BUFFER_SIZE = 2*1024*1024*1024  # Buffer size (2GB)

# Pattern-specific parameters
SKIP_DISTANCES = [1, 4, 16, 64, 256]  # Skip distances for skip list
INDEX_ENTRIES = [1000, 10000, 50000]  # Index sizes
HOTSPOT_RATIOS = [0.1, 0.2, 0.5]  # Hotspot ratios
```

### Add Custom Visualizations
The script is modular - you can add new visualization functions:
```python
def create_custom_figures(df):
    # Your custom visualization code
    pass
```

## Performance Insights

### Expected Results:
1. **Sequential access** typically shows highest bandwidth
2. **Skip list** performance depends on skip distance and cache line utilization
3. **Random access** shows lowest bandwidth due to poor locality
4. **Indexed access** performance varies with hotspot ratio and cache behavior

### CXL Memory Testing:
For CXL memory testing, use appropriate NUMA node:
```bash
# Modify NUMA node in the script or pass as parameter
numa_node=2  # CXL memory node
```

## Troubleshooting

### Common Issues:
1. **Missing executables**: Run `make patterns` first
2. **Permission denied**: Use `chmod +x` on scripts
3. **Out of memory**: Reduce `BUFFER_SIZE` or thread count
4. **NUMA errors**: Check available NUMA nodes with `numactl -H`

### Debug Mode:
Add verbose output by modifying the script:
```python
# Add after imports
import logging
logging.basicConfig(level=logging.DEBUG)
```