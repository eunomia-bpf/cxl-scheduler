# Memory Access Pattern Benchmarks

This directory contains several microbenchmarks that implement different memory access patterns with configurable read/write ratios (0-1).

## Available Access Patterns

### 1. Sequential Access (`double_bandwidth`)
- **Pattern**: Sequential memory access with wrap-around
- **Use Case**: Streaming workloads, video processing
- **Characteristics**: High spatial locality, predictable access

### 2. Random Access (`random_access_bandwidth`)
- **Pattern**: Uniformly random access across the entire buffer
- **Use Case**: Hash tables, random lookups
- **Characteristics**: Poor spatial locality, unpredictable access
- **Command**: `./random_access_bandwidth -r <read_ratio>`

### 3. Skip List Access (`skiplist_access_bandwidth`)
- **Pattern**: Fixed-stride access with configurable skip distance
- **Use Case**: Skip lists, strided array access, matrix operations
- **Characteristics**: Regular pattern, moderate spatial locality
- **Command**: `./skiplist_access_bandwidth -r <read_ratio> -k <skip_distance>`

### 4. Indexed Access (`indexed_access_bandwidth`)
- **Pattern**: Index-based access with hotspot distribution
- **Use Case**: Database indexes, B-trees, hash tables with hot keys
- **Characteristics**: Hotspot behavior, cache-friendly for hot entries
- **Command**: `./indexed_access_bandwidth -r <read_ratio> -i <index_entries> -H <hotspot_ratio>`

## Read/Write Ratio Configuration

All benchmarks support configurable read/write ratios using the `-r` flag:
- `-r 1.0`: 100% reads (read-only workload)
- `-r 0.8`: 80% reads, 20% writes
- `-r 0.5`: 50% reads, 50% writes (balanced)
- `-r 0.2`: 20% reads, 80% writes
- `-r 0.0`: 100% writes (write-only workload)

## Building

```bash
# Build all access pattern benchmarks
make patterns

# Build everything
make all
```

## Testing

```bash
# Run comprehensive tests with various read/write ratios
make test

# Run quick 5-second tests
make quicktest
```

## Common Options

All benchmarks support these options:
- `-b, --buffer-size`: Total buffer size in bytes (default: 1GB)
- `-s, --block-size`: Block size for operations (default: 4KB)
- `-t, --threads`: Number of threads (default: 4)
- `-d, --duration`: Test duration in seconds (default: 60)
- `-r, --read-ratio`: Ratio of read operations (0.0-1.0)
- `-B, --max-bandwidth`: Bandwidth limit in MB/s (0=unlimited)
- `-N, --numa-node`: NUMA node to bind threads (default: 1)
- `-n, --no-numa`: Disable NUMA binding

## Example Usage

```bash
# Random access with 90% reads on NUMA node 2
./random_access_bandwidth -r 0.9 -N 2 -t 8 -d 30

# Skip list with 64KB stride, 100% writes
./skiplist_access_bandwidth -r 0.0 -k 16 -t 4

# Indexed access simulating database with 30% hot entries
./indexed_access_bandwidth -r 0.7 -i 50000 -H 0.3 -t 16

# Sequential access with bandwidth limit
./double_bandwidth -r 0.5 -B 10000 -t 4
```

## Performance Characteristics

1. **Sequential Access**: Highest bandwidth due to prefetching and cache line utilization
2. **Skip List Access**: Good bandwidth with regular patterns, performance depends on skip distance
3. **Random Access**: Lower bandwidth due to cache misses and lack of prefetching
4. **Indexed Access**: Variable performance based on hotspot ratio and cache behavior

## CXL Memory Testing

For CXL memory testing, ensure you:
1. Use the appropriate NUMA node where CXL memory is attached
2. Consider the higher latency of CXL memory compared to local DRAM
3. Monitor bandwidth utilization with tools in `/pcm/`

```bash
# Example: Test CXL memory on NUMA node 2
./random_access_bandwidth -N 2 -b 8G -r 0.8 -t 32 -d 60
```