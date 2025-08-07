#!/bin/bash

# CXL Workload Generator - Comprehensive Test Suite
# This script tests all functionality of the workload-gen tool

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Test counters
TESTS_PASSED=0
TESTS_FAILED=0
TOTAL_TESTS=0

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[PASS]${NC} $1"
    ((TESTS_PASSED++))
}

log_error() {
    echo -e "${RED}[FAIL]${NC} $1"
    ((TESTS_FAILED++))
}

log_warning() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

# Test function wrapper
run_test() {
    local test_name="$1"
    local test_command="$2"
    ((TOTAL_TESTS++))
    
    log_info "Running test: $test_name"
    
    if eval "$test_command" &>/dev/null; then
        log_success "$test_name"
    else
        log_error "$test_name"
    fi
}

# Cleanup function
cleanup() {
    log_info "Cleaning up test artifacts..."
    rm -f test_output_*.json
    rm -f patterns/test_*.json
}

# Setup function
setup() {
    log_info "Setting up test environment..."
    
    # Create output directories if they don't exist
    mkdir -p patterns
    mkdir -p configs
    mkdir -p test_results
    
    # Build the project
    log_info "Building workload-gen..."
    if ! cargo build --release; then
        log_error "Failed to build workload-gen"
        exit 1
    fi
    
    log_success "Setup completed"
}

# Test 1: Basic help functionality
test_help() {
    log_info "Testing help functionality..."
    
    run_test "Basic help" "cargo run --release -- --help"
    run_test "Generate help" "cargo run --release -- generate --help"
    run_test "Exec help" "cargo run --release -- exec --help"
    run_test "Schedule help" "cargo run --release -- schedule --help"
}

# Test 2: Pattern generation from command line
test_generate_cli() {
    log_info "Testing pattern generation from command line..."
    
    run_test "Sequential generation" "cargo run --release -- generate --workload-type sequential --operations 100 --threads 2 --output patterns/test_sequential.json"
    run_test "Random generation" "cargo run --release -- generate --workload-type random --operations 150 --threads 3 --output patterns/test_random.json"
    run_test "Database generation" "cargo run --release -- generate --workload-type database --operations 200 --threads 4 --output patterns/test_database.json"
    run_test "Analytics generation" "cargo run --release -- generate --workload-type analytics --operations 100 --threads 2 --output patterns/test_analytics.json"
    run_test "Cache generation" "cargo run --release -- generate --workload-type cache --operations 300 --threads 6 --output patterns/test_cache.json"
    run_test "Mixed generation" "cargo run --release -- generate --workload-type mixed --operations 250 --threads 5 --output patterns/test_mixed.json"
}

# Test 3: Pattern generation from workload files
test_generate_workload() {
    log_info "Testing pattern generation from workload files..."
    
    run_test "Database workload" "cargo run --release -- generate --workload workloads/database.json --output patterns/test_db_workload.json"
    run_test "Sequential workload" "cargo run --release -- generate --workload workloads/sequential.json --output patterns/test_seq_workload.json"
    run_test "Random workload" "cargo run --release -- generate --workload workloads/random.json --output patterns/test_random_workload.json"
    run_test "Hotspot workload" "cargo run --release -- generate --workload workloads/hotspot.json --output patterns/test_hotspot_workload.json"
    run_test "Analytics workload" "cargo run --release -- generate --workload workloads/analytics.json --output patterns/test_analytics_workload.json"
    run_test "Cache workload" "cargo run --release -- generate --workload workloads/cache.json --output patterns/test_cache_workload.json"
    run_test "Mixed workload" "cargo run --release -- generate --workload workloads/mixed.json --output patterns/test_mixed_workload.json"
}

# Test 4: Pattern execution (basic)
test_exec_basic() {
    log_info "Testing basic pattern execution..."
    
    run_test "Simple pattern execution" "timeout 10s cargo run --release -- exec --pattern patterns/simple_read_write.json --duration 2"
    run_test "Multi-thread pattern execution" "timeout 10s cargo run --release -- exec --pattern patterns/multi_thread.json --duration 2"
    run_test "Generated sequential execution" "timeout 10s cargo run --release -- exec --pattern patterns/test_sequential.json --duration 2"
    run_test "Generated database execution" "timeout 10s cargo run --release -- exec --pattern patterns/test_database.json --duration 2"
}

# Test 5: Pattern execution with configurations
test_exec_advanced() {
    log_info "Testing advanced pattern execution with configurations..."
    
    run_test "Execution with address map" "timeout 10s cargo run --release -- exec --pattern patterns/simple_read_write.json --address-map configs/basic_address_map.json --duration 2"
    run_test "Execution with schedule map" "timeout 10s cargo run --release -- exec --pattern patterns/multi_thread.json --schedule-map configs/numa_schedule_map.json --duration 2"
    run_test "Execution with execution config" "timeout 10s cargo run --release -- exec --pattern patterns/simple_read_write.json --execution-config configs/execution_config.json"
    run_test "Full configuration execution" "timeout 15s cargo run --release -- exec --pattern patterns/multi_thread.json --address-map configs/basic_address_map.json --schedule-map configs/numa_schedule_map.json --execution-config configs/execution_config.json"
}

# Test 6: Pattern execution with output
test_exec_output() {
    log_info "Testing pattern execution with output files..."
    
    run_test "Execution with output" "timeout 10s cargo run --release -- exec --pattern patterns/simple_read_write.json --duration 2 --output test_results/simple_results.json"
    run_test "Verbose execution with output" "timeout 10s cargo run --release -- exec --pattern patterns/multi_thread.json --duration 2 --verbose --output test_results/multi_results.json"
}

# Test 7: Schedule analysis
test_schedule() {
    log_info "Testing schedule analysis functionality..."
    
    run_test "Schedule analysis" "cargo run --release -- schedule --pattern patterns/multi_thread.json --analyze"
    run_test "Schedule config generation" "cargo run --release -- schedule --pattern patterns/multi_thread.json --generate-config --output test_results/recommended_schedule.json"
    run_test "Combined schedule operations" "cargo run --release -- schedule --pattern patterns/simple_read_write.json --analyze --generate-config --output test_results/simple_schedule.json"
}

# Test 8: Error handling
test_error_handling() {
    log_info "Testing error handling..."
    
    # These should fail gracefully
    run_test "Invalid workload type" "! cargo run --release -- generate --workload-type invalid --output patterns/test_invalid.json"
    run_test "Missing pattern file" "! cargo run --release -- exec --pattern patterns/nonexistent.json --duration 2"
    run_test "Invalid JSON file" "! echo 'invalid json' > patterns/test_invalid.json && cargo run --release -- exec --pattern patterns/test_invalid.json --duration 2"
}

# Test 9: File validation
test_file_validation() {
    log_info "Testing generated file validation..."
    
    # Check if generated pattern files are valid JSON
    for pattern_file in patterns/test_*.json; do
        if [ -f "$pattern_file" ]; then
            run_test "JSON validation for $(basename $pattern_file)" "python3 -m json.tool $pattern_file > /dev/null"
        fi
    done
    
    # Check if result files are valid JSON
    for result_file in test_results/*.json; do
        if [ -f "$result_file" ]; then
            run_test "JSON validation for $(basename $result_file)" "python3 -m json.tool $result_file > /dev/null"
        fi
    done
}

# Test 10: Performance smoke test
test_performance() {
    log_info "Running performance smoke tests..."
    
    # Generate larger patterns and test execution
    run_test "Large sequential pattern" "cargo run --release -- generate --workload-type sequential --operations 5000 --threads 8 --output patterns/test_large_seq.json"
    run_test "Large pattern execution" "timeout 30s cargo run --release -- exec --pattern patterns/test_large_seq.json --duration 5"
}

# Main execution
main() {
    echo "======================================"
    echo "CXL Workload Generator Test Suite"
    echo "======================================"
    
    # Setup
    setup
    
    # Run all tests
    test_help
    test_generate_cli
    test_generate_workload
    test_exec_basic
    test_exec_advanced
    test_exec_output
    test_schedule
    test_error_handling
    test_file_validation
    test_performance
    
    # Summary
    echo ""
    echo "======================================"
    echo "Test Summary"
    echo "======================================"
    echo "Total tests: $TOTAL_TESTS"
    echo -e "Passed: ${GREEN}$TESTS_PASSED${NC}"
    echo -e "Failed: ${RED}$TESTS_FAILED${NC}"
    
    if [ $TESTS_FAILED -eq 0 ]; then
        echo -e "${GREEN}All tests passed!${NC}"
        cleanup
        exit 0
    else
        echo -e "${RED}Some tests failed. Check the output above.${NC}"
        exit 1
    fi
}

# Trap cleanup on exit
trap cleanup EXIT

# Run main
main "$@" 