CXX = g++
CXXFLAGS = -std=c++17 -O3 -Wall -Wextra -pthread
LIBS = -lnuma

# All targets
TARGETS = double_bandwidth double_bandwidth_thread cxl_memory_test \
          random_access_bandwidth skiplist_access_bandwidth indexed_access_bandwidth

# Pattern-specific targets
PATTERN_TARGETS = random_access_bandwidth skiplist_access_bandwidth indexed_access_bandwidth

.PHONY: all clean patterns test quicktest

all: $(TARGETS)

# Build only the new access pattern implementations
patterns: $(PATTERN_TARGETS)

# Individual targets
double_bandwidth: double_bandwidth.cpp
	$(CXX) $(CXXFLAGS) -o $@ $< $(LIBS)

double_bandwidth_thread: double_bandwidth_thread.cpp
	$(CXX) $(CXXFLAGS) -o $@ $< $(LIBS)

cxl_memory_test: cxl_memory_test.cpp
	$(CXX) $(CXXFLAGS) -o $@ $< $(LIBS)

random_access_bandwidth: random_access_bandwidth.cpp
	$(CXX) $(CXXFLAGS) -o $@ $< $(LIBS)

skiplist_access_bandwidth: skiplist_access_bandwidth.cpp
	$(CXX) $(CXXFLAGS) -o $@ $< $(LIBS)

indexed_access_bandwidth: indexed_access_bandwidth.cpp
	$(CXX) $(CXXFLAGS) -o $@ $< $(LIBS)

# Test targets
test: patterns
	@echo "Testing all access patterns with different read/write ratios..."
	@echo "=== Testing Random Access Pattern ==="
	./random_access_bandwidth -d 5 -r 1.0 -t 2  # 100% reads
	./random_access_bandwidth -d 5 -r 0.5 -t 2  # 50/50 read/write
	./random_access_bandwidth -d 5 -r 0.0 -t 2  # 100% writes
	@echo "\n=== Testing Skip List Access Pattern ==="
	./skiplist_access_bandwidth -d 5 -r 1.0 -t 2 -k 32  # 100% reads
	./skiplist_access_bandwidth -d 5 -r 0.5 -t 2 -k 32  # 50/50 read/write
	./skiplist_access_bandwidth -d 5 -r 0.0 -t 2 -k 32  # 100% writes
	@echo "\n=== Testing Indexed Access Pattern ==="
	./indexed_access_bandwidth -d 5 -r 1.0 -t 2 -i 5000  # 100% reads
	./indexed_access_bandwidth -d 5 -r 0.5 -t 2 -i 5000  # 50/50 read/write
	./indexed_access_bandwidth -d 5 -r 0.0 -t 2 -i 5000  # 100% writes

quicktest: patterns
	@echo "Quick test of all access patterns (5 seconds each)..."
	./random_access_bandwidth -d 5 -r 0.8 -t 4
	./skiplist_access_bandwidth -d 5 -r 0.8 -t 4 -k 16
	./indexed_access_bandwidth -d 5 -r 0.8 -t 4 -i 1000

clean:
	rm -f $(TARGETS)

install-deps:
	@echo "Installing NUMA development libraries..."
	@echo "On Ubuntu/Debian: sudo apt-get install libnuma-dev"
	@echo "On RHEL/CentOS: sudo yum install numactl-devel"
	@echo "On Fedora: sudo dnf install numactl-devel"

help:
	@echo "Available targets:"
	@echo "  all         - Build all executables"
	@echo "  patterns    - Build only the new access pattern benchmarks"
	@echo "  test        - Run comprehensive tests on all access patterns"
	@echo "  quicktest   - Run quick 5-second tests on all access patterns"
	@echo "  clean       - Remove all build artifacts"
	@echo "  install-deps - Show commands to install NUMA dependencies"
	@echo "  help        - Show this help message"
	@echo ""
	@echo "Individual targets:"
	@echo "  double_bandwidth         - Sequential access pattern"
	@echo "  random_access_bandwidth  - Random access pattern"
	@echo "  skiplist_access_bandwidth - Skip list access pattern"
	@echo "  indexed_access_bandwidth - Indexed/hash table access pattern" 