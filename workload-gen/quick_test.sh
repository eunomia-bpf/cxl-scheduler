#!/bin/bash

# Quick Test Script for CXL Workload Generator
# Tests basic functionality quickly

set -e

echo "🚀 Running Quick Tests for CXL Workload Generator"
echo "================================================"

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m'

# Test counter
passed=0
failed=0

test_command() {
    local name="$1"
    local cmd="$2"
    echo -e "\n${BLUE}Testing:${NC} $name"
    
    if eval "$cmd" &>/dev/null; then
        echo -e "${GREEN}✓ PASS${NC}: $name"
        ((passed++))
    else
        echo -e "${RED}✗ FAIL${NC}: $name"
        ((failed++))
    fi
}

# Build first
echo "Building workload-gen..."
cargo build --release

# Create test directories
mkdir -p test_patterns test_configs test_results

echo -e "\n🧪 Running Basic Tests..."

# Test 1: Generate patterns
test_command "Generate sequential pattern" \
    "cargo run --release -- generate --workload-type sequential --operations 50 --threads 2 --output test_patterns/seq.json"

test_command "Generate database pattern" \
    "cargo run --release -- generate --workload-type database --operations 100 --threads 4 --output test_patterns/db.json"

test_command "Generate from workload file" \
    "cargo run --release -- generate --workload workloads/database.json --output test_patterns/db_workload.json"

# Test 2: Execute patterns
test_command "Execute simple pattern" \
    "timeout 5s cargo run --release -- exec --pattern patterns/simple_read_write.json --duration 1"

test_command "Execute generated pattern" \
    "timeout 5s cargo run --release -- exec --pattern test_patterns/seq.json --duration 1"

test_command "Execute with output" \
    "timeout 5s cargo run --release -- exec --pattern test_patterns/db.json --duration 1 --output test_results/db_result.json"

# Test 3: Schedule analysis
test_command "Schedule analysis" \
    "cargo run --release -- schedule --pattern patterns/multi_thread.json --analyze"

test_command "Generate schedule config" \
    "cargo run --release -- schedule --pattern patterns/multi_thread.json --generate-config --output test_results/schedule.json"

# Test 4: Help commands
test_command "Main help" \
    "cargo run --release -- --help"

test_command "Generate help" \
    "cargo run --release -- generate --help"

test_command "Exec help" \
    "cargo run --release -- exec --help"

# Summary
echo -e "\n📊 Test Summary"
echo "==============="
echo -e "Passed: ${GREEN}$passed${NC}"
echo -e "Failed: ${RED}$failed${NC}"

if [ $failed -eq 0 ]; then
    echo -e "\n${GREEN}🎉 All quick tests passed!${NC}"
    echo "You can run './test_all.sh' for comprehensive testing."
else
    echo -e "\n${RED}❌ Some tests failed.${NC}"
    exit 1
fi

# Cleanup
rm -rf test_patterns test_configs test_results 