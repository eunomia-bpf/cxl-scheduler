#!/bin/bash

# Benchmark Test Script for CXL Workload Generator
# Tests performance characteristics and generates benchmark reports

set -e

echo "⚡ CXL Workload Generator Benchmark Suite"
echo "========================================"

# Configuration
BENCHMARK_DIR="benchmark_results"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
REPORT_FILE="$BENCHMARK_DIR/benchmark_report_$TIMESTAMP.md"

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m'

# Create benchmark directory
mkdir -p "$BENCHMARK_DIR"

# Initialize report
cat > "$REPORT_FILE" << EOF
# CXL Workload Generator Benchmark Report

**Generated:** $(date)
**System:** $(uname -a)

## Test Configuration

| Test Type | Operations | Threads | Duration | Block Size |
|-----------|------------|---------|----------|------------|
EOF

echo -e "${BLUE}[INFO]${NC} Building workload-gen in release mode..."
cargo build --release

echo -e "${BLUE}[INFO]${NC} Starting benchmark tests..."

# Benchmark function
run_benchmark() {
    local name="$1"
    local workload_type="$2"
    local operations="$3"
    local threads="$4"
    local duration="$5"
    local block_size="$6"
    
    echo -e "\n${YELLOW}[BENCH]${NC} Running: $name"
    
    local pattern_file="$BENCHMARK_DIR/pattern_${name,,}.json"
    local result_file="$BENCHMARK_DIR/result_${name,,}.json"
    
    # Generate pattern
    echo "  Generating pattern..."
    cargo run --release -- generate \
        --workload-type "$workload_type" \
        --operations "$operations" \
        --threads "$threads" \
        --block-size "$block_size" \
        --output "$pattern_file" >/dev/null 2>&1
    
    # Execute and time
    echo "  Executing pattern..."
    local start_time=$(date +%s.%N)
    
    cargo run --release -- exec \
        --pattern "$pattern_file" \
        --duration "$duration" \
        --output "$result_file" >/dev/null 2>&1
    
    local end_time=$(date +%s.%N)
    local runtime=$(echo "$end_time - $start_time" | bc -l)
    
    # Extract metrics from result
    if [ -f "$result_file" ]; then
        local ops_per_sec=$(python3 -c "import json; data=json.load(open('$result_file')); print(f'{data[\"operations_per_second\"]:.2f}')" 2>/dev/null || echo "N/A")
        local read_mbps=$(python3 -c "import json; data=json.load(open('$result_file')); print(f'{data[\"read_throughput_mbps\"]:.2f}')" 2>/dev/null || echo "N/A")
        local write_mbps=$(python3 -c "import json; data=json.load(open('$result_file')); print(f'{data[\"write_throughput_mbps\"]:.2f}')" 2>/dev/null || echo "N/A")
        local avg_latency=$(python3 -c "import json; data=json.load(open('$result_file')); print(f'{data[\"average_latency_ns\"]:.0f}')" 2>/dev/null || echo "N/A")
    else
        local ops_per_sec="N/A"
        local read_mbps="N/A"
        local write_mbps="N/A"
        local avg_latency="N/A"
    fi
    
    echo "  Results: ${ops_per_sec} ops/s, ${read_mbps} MB/s read, ${write_mbps} MB/s write"
    
    # Add to report
    cat >> "$REPORT_FILE" << EOF
| $name | $operations | $threads | ${duration}s | ${block_size}B |

**$name Results:**
- Operations/sec: $ops_per_sec
- Read throughput: $read_mbps MB/s
- Write throughput: $write_mbps MB/s
- Average latency: ${avg_latency} ns
- Total runtime: ${runtime}s

EOF
}

# Benchmark suite
echo -e "\n${BLUE}[INFO]${NC} Running benchmark suite..."

# Small workloads
run_benchmark "Small_Sequential" "sequential" 1000 2 5 4096
run_benchmark "Small_Random" "random" 1000 2 5 4096
run_benchmark "Small_Database" "database" 1000 4 5 8192

# Medium workloads
run_benchmark "Medium_Sequential" "sequential" 5000 4 10 4096
run_benchmark "Medium_Random" "random" 5000 4 10 4096
run_benchmark "Medium_Database" "database" 5000 8 10 8192
run_benchmark "Medium_Analytics" "analytics" 2000 4 10 1048576

# Large workloads
run_benchmark "Large_Sequential" "sequential" 10000 8 15 4096
run_benchmark "Large_Database" "database" 10000 8 15 8192
run_benchmark "Large_Mixed" "mixed" 8000 6 15 4096

# High thread count
run_benchmark "HighThread_Sequential" "sequential" 5000 16 10 4096
run_benchmark "HighThread_Database" "database" 5000 16 10 8192

# Different block sizes
run_benchmark "SmallBlock_Sequential" "sequential" 2000 4 8 1024
run_benchmark "LargeBlock_Sequential" "sequential" 1000 4 8 65536

# Finalize report
cat >> "$REPORT_FILE" << EOF

## System Information

\`\`\`
$(cargo --version)
$(rustc --version)
$(cat /proc/cpuinfo | grep "model name" | head -1)
$(cat /proc/meminfo | grep "MemTotal")
\`\`\`

## Notes

- All tests run with release build optimizations
- Execution time includes pattern loading and setup
- Throughput calculated by workload-gen based on actual operations
- Results may vary based on system load and hardware

EOF

echo -e "\n${GREEN}[SUCCESS]${NC} Benchmark completed!"
echo -e "${BLUE}[INFO]${NC} Report saved to: $REPORT_FILE"
echo -e "${BLUE}[INFO]${NC} Benchmark artifacts saved to: $BENCHMARK_DIR"

# Show quick summary
echo -e "\n📊 Quick Summary:"
echo "=================="
ls -la "$BENCHMARK_DIR"/*.json | wc -l | xargs echo "Generated files:"
echo "Report file: $(basename $REPORT_FILE)"

if command -v python3 >/dev/null 2>&1; then
    echo -e "\n🔍 You can analyze results with:"
    echo "python3 -c \"import json; [print(f'{f}: {json.load(open(f))['operations_per_second']:.1f} ops/s') for f in ['$BENCHMARK_DIR/result_'*'.json'] if open(f)]\" 2>/dev/null || echo 'Results available in JSON files'"
fi 