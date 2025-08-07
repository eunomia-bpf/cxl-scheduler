/**
 * indexed_access_bandwidth.cpp - Indexed access pattern bandwidth microbenchmark
 *
 * This microbenchmark measures bandwidth with indexed access patterns,
 * simulating database index lookups or hash table accesses with configurable 
 * read/write ratios from 0 to 1.
 */

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <getopt.h>
#include <iostream>
#include <mutex>
#include <numa.h>
#include <random>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <thread>
#include <unistd.h>
#include <vector>

// Get thread ID
pid_t gettid() { return syscall(SYS_gettid); }

// Default parameters
constexpr size_t DEFAULT_BUFFER_SIZE = 1 * 1024 * 1024 * 1024UL; // 1GB
constexpr size_t DEFAULT_BLOCK_SIZE = 4096;                      // 4KB
constexpr int DEFAULT_DURATION = 60;                             // seconds
constexpr int DEFAULT_NUM_THREADS = 4;                          // total threads
constexpr float DEFAULT_READ_RATIO = 0.5;                       // 50% reads
constexpr size_t DEFAULT_MAX_BANDWIDTH = 0;                     // 0 means unlimited (MB/s)
constexpr int DEFAULT_NUMA_NODE = 1;                            // Default NUMA node
constexpr size_t DEFAULT_INDEX_ENTRIES = 10000;                 // Default number of index entries
constexpr float DEFAULT_HOTSPOT_RATIO = 0.2;                    // 20% of indices are hot

struct ThreadStats {
  size_t bytes_processed = 0;
  size_t operations = 0;
  size_t reads = 0;
  size_t writes = 0;
  int thread_id = 0;
  size_t cache_hits = 0;
  size_t cache_misses = 0;
};

// Rate limiter using token bucket algorithm
class RateLimiter {
private:
  std::mutex mutex_;
  size_t tokens_;
  size_t max_tokens_;
  size_t tokens_per_second_;
  std::chrono::steady_clock::time_point last_refill_;

public:
  RateLimiter(size_t max_bandwidth_mbps)
      : tokens_(0), max_tokens_(0), tokens_per_second_(0) {
    if (max_bandwidth_mbps > 0) {
      max_tokens_ = max_bandwidth_mbps * 1024 * 1024; // Convert MB/s to bytes/s
      tokens_per_second_ = max_tokens_;
      tokens_ = max_tokens_;
    }
    last_refill_ = std::chrono::steady_clock::now();
  }

  bool acquire(size_t bytes) {
    if (tokens_per_second_ == 0) {
      return true; // Unlimited
    }

    std::lock_guard<std::mutex> lock(mutex_);

    // Refill tokens based on elapsed time
    auto now = std::chrono::steady_clock::now();
    auto elapsed = std::chrono::duration_cast<std::chrono::microseconds>(
        now - last_refill_);

    if (elapsed.count() > 0) {
      size_t new_tokens = (tokens_per_second_ * elapsed.count()) / 1000000;
      tokens_ = std::min(tokens_ + new_tokens, max_tokens_);
      last_refill_ = now;
    }

    // Check if we have enough tokens
    if (tokens_ >= bytes) {
      tokens_ -= bytes;
      return true;
    }

    return false;
  }

  void wait_for_tokens(size_t bytes) {
    if (tokens_per_second_ == 0) {
      return; // Unlimited
    }

    while (!acquire(bytes)) {
      std::this_thread::sleep_for(std::chrono::microseconds(100));
    }
  }
};

struct BenchmarkConfig {
  size_t buffer_size = DEFAULT_BUFFER_SIZE;
  size_t block_size = DEFAULT_BLOCK_SIZE;
  int duration = DEFAULT_DURATION;
  int num_threads = DEFAULT_NUM_THREADS;
  float read_ratio = DEFAULT_READ_RATIO;
  size_t max_bandwidth_mbps = DEFAULT_MAX_BANDWIDTH;
  int numa_node = DEFAULT_NUMA_NODE;
  bool enable_numa = true;
  size_t index_entries = DEFAULT_INDEX_ENTRIES;
  float hotspot_ratio = DEFAULT_HOTSPOT_RATIO;
};

void print_usage(const char *prog_name) {
  std::cerr
      << "Usage: " << prog_name << " [OPTIONS]\n"
      << "Indexed Access Pattern Bandwidth Benchmark\n"
      << "Options:\n"
      << "  -b, --buffer-size=SIZE    Total buffer size in bytes (default: 1GB)\n"
      << "  -s, --block-size=SIZE     Block size for read/write operations (default: 4KB)\n"
      << "  -t, --threads=NUM         Total number of threads (default: 4)\n"
      << "  -d, --duration=SECONDS    Test duration in seconds (default: 60)\n"
      << "  -r, --read-ratio=RATIO    Ratio of read operations (0.0-1.0, default: 0.5)\n"
      << "  -B, --max-bandwidth=MB/s  Maximum total bandwidth in MB/s (0=unlimited, default: 0)\n"
      << "  -N, --numa-node=NODE      Bind threads to a specific NUMA node (default: 1)\n"
      << "  -n, --no-numa             Disable NUMA binding\n"
      << "  -i, --index-entries=NUM   Number of index entries (default: 10000)\n"
      << "  -H, --hotspot-ratio=RATIO Ratio of hot index entries (0.0-1.0, default: 0.2)\n"
      << "  -h, --help                Show this help message\n\n"
      << "Examples:\n"
      << "  " << prog_name << " -r 1.0 -i 50000      # 100% reads, 50k indices\n"
      << "  " << prog_name << " -r 0.0              # 100% writes\n"
      << "  " << prog_name << " -r 0.8 -t 8 -H 0.1   # 80% reads, 10% hot entries\n";
}

BenchmarkConfig parse_args(int argc, char *argv[]) {
  BenchmarkConfig config;

  static struct option long_options[] = {
      {"buffer-size", required_argument, 0, 'b'},
      {"block-size", required_argument, 0, 's'},
      {"threads", required_argument, 0, 't'},
      {"duration", required_argument, 0, 'd'},
      {"read-ratio", required_argument, 0, 'r'},
      {"max-bandwidth", required_argument, 0, 'B'},
      {"numa-node", required_argument, 0, 'N'},
      {"no-numa", no_argument, 0, 'n'},
      {"index-entries", required_argument, 0, 'i'},
      {"hotspot-ratio", required_argument, 0, 'H'},
      {"help", no_argument, 0, 'h'},
      {0, 0, 0, 0}};

  int opt, option_index = 0;
  while ((opt = getopt_long(argc, argv, "b:s:t:d:r:B:N:ni:H:h", long_options,
                            &option_index)) != -1) {
    switch (opt) {
    case 'b':
      config.buffer_size = std::stoull(optarg);
      break;
    case 's':
      config.block_size = std::stoull(optarg);
      break;
    case 't':
      config.num_threads = std::stoi(optarg);
      break;
    case 'd':
      config.duration = std::stoi(optarg);
      break;
    case 'r':
      config.read_ratio = std::stof(optarg);
      if (config.read_ratio < 0.0 || config.read_ratio > 1.0) {
        std::cerr << "Read ratio must be between 0.0 and 1.0\n";
        exit(1);
      }
      break;
    case 'B':
      config.max_bandwidth_mbps = std::stoull(optarg);
      break;
    case 'N':
      config.numa_node = std::stoi(optarg);
      break;
    case 'n':
      config.enable_numa = false;
      break;
    case 'i':
      config.index_entries = std::stoull(optarg);
      if (config.index_entries == 0) {
        std::cerr << "Index entries must be greater than 0\n";
        exit(1);
      }
      break;
    case 'H':
      config.hotspot_ratio = std::stof(optarg);
      if (config.hotspot_ratio < 0.0 || config.hotspot_ratio > 1.0) {
        std::cerr << "Hotspot ratio must be between 0.0 and 1.0\n";
        exit(1);
      }
      break;
    case 'h':
      print_usage(argv[0]);
      exit(0);
    default:
      print_usage(argv[0]);
      exit(1);
    }
  }

  return config;
}

// Generate index table with hotspot distribution
std::vector<size_t> generate_index_table(size_t num_entries, size_t max_blocks, 
                                        float hotspot_ratio) {
  std::vector<size_t> index_table(num_entries);
  std::random_device rd;
  std::mt19937 gen(rd());
  
  size_t hotspot_entries = static_cast<size_t>(num_entries * hotspot_ratio);
  size_t hotspot_blocks = static_cast<size_t>(max_blocks * 0.1); // 10% of blocks are hot
  
  std::uniform_int_distribution<size_t> hot_dist(0, hotspot_blocks - 1);
  std::uniform_int_distribution<size_t> cold_dist(hotspot_blocks, max_blocks - 1);
  
  // Fill hotspot entries
  for (size_t i = 0; i < hotspot_entries; ++i) {
    index_table[i] = hot_dist(gen);
  }
  
  // Fill cold entries
  for (size_t i = hotspot_entries; i < num_entries; ++i) {
    index_table[i] = cold_dist(gen);
  }
  
  // Shuffle to mix hot and cold entries
  std::shuffle(index_table.begin(), index_table.end(), gen);
  
  return index_table;
}

void indexed_access_thread(void *buffer, size_t buffer_size, size_t block_size,
                          const std::vector<size_t> &index_table,
                          std::atomic<bool> &stop_flag, ThreadStats &stats,
                          RateLimiter *rate_limiter, int thread_id,
                          float read_ratio, int numa_node, bool enable_numa) {
  std::vector<char> local_buffer(block_size);
  
  // Initialize random number generators
  std::random_device rd;
  std::mt19937 gen(rd());
  std::uniform_int_distribution<size_t> index_dist(0, index_table.size() - 1);
  std::uniform_real_distribution<float> op_dist(0.0, 1.0);
  
  // Simple cache simulation (last accessed indices)
  constexpr size_t CACHE_SIZE = 16;
  std::vector<size_t> cache(CACHE_SIZE, SIZE_MAX);
  size_t cache_pos = 0;
  
  // Save thread ID
  stats.thread_id = thread_id;

  // NUMA binding
  if (enable_numa) {
    if (numa_run_on_node(numa_node) != 0) {
      std::cerr << "Warning: Failed to bind thread " << thread_id
                << " to NUMA node " << numa_node << ": " << strerror(errno)
                << std::endl;
    }
  }

  std::cout << "Indexed access thread started with ID: " << thread_id
            << " (TID: " << gettid() << ")"
            << (enable_numa ? " [NUMA node " + std::to_string(numa_node) + "]" : "")
            << " Read ratio: " << read_ratio << std::endl;

  // Fill write buffer with pattern
  for (size_t i = 0; i < block_size; ++i) {
    local_buffer[i] = 'I' + (thread_id % 26);
  }

  while (!stop_flag.load(std::memory_order_relaxed)) {
    // Wait for rate limiter tokens
    if (rate_limiter) {
      rate_limiter->wait_for_tokens(block_size);
    }

    // Get random index
    size_t index_pos = index_dist(gen);
    size_t block_num = index_table[index_pos];
    size_t byte_offset = block_num * block_size;

    // Check cache
    bool cache_hit = false;
    for (size_t i = 0; i < CACHE_SIZE; ++i) {
      if (cache[i] == block_num) {
        cache_hit = true;
        stats.cache_hits++;
        break;
      }
    }
    if (!cache_hit) {
      stats.cache_misses++;
      // Update cache
      cache[cache_pos] = block_num;
      cache_pos = (cache_pos + 1) % CACHE_SIZE;
    }

    // Decide whether to read or write based on read_ratio
    bool is_read = op_dist(gen) < read_ratio;

    if (is_read) {
      // Read operation
      std::memcpy(local_buffer.data(), static_cast<char *>(buffer) + byte_offset,
                  block_size);
      stats.reads++;
    } else {
      // Write operation - include index position in data for verification
      *reinterpret_cast<size_t*>(local_buffer.data()) = index_pos;
      std::memcpy(static_cast<char *>(buffer) + byte_offset, local_buffer.data(),
                  block_size);
      stats.writes++;
    }

    // Update statistics
    stats.bytes_processed += block_size;
    stats.operations++;
  }
}

int main(int argc, char *argv[]) {
  BenchmarkConfig config = parse_args(argc, argv);

  // Initialize NUMA
  if (numa_available() < 0) {
    std::cerr << "Warning: NUMA is not available on this system\n";
    config.enable_numa = false;
  }

  // Calculate total blocks and validate
  size_t total_blocks = config.buffer_size / config.block_size;
  if (config.index_entries > total_blocks * 10) {
    std::cerr << "Warning: Index entries (" << config.index_entries 
              << ") is very large compared to total blocks (" << total_blocks 
              << "). This may cause poor locality.\n";
  }

  std::cout << "\n=== Indexed Access Pattern Bandwidth Benchmark ===\n";
  std::cout << "Buffer size: " << config.buffer_size / (1024 * 1024) << " MB\n";
  std::cout << "Block size: " << config.block_size << " bytes\n";
  std::cout << "Total blocks: " << total_blocks << "\n";
  std::cout << "Threads: " << config.num_threads << "\n";
  std::cout << "Duration: " << config.duration << " seconds\n";
  std::cout << "Read ratio: " << config.read_ratio << " (Read: "
            << static_cast<int>(config.read_ratio * 100) << "%, Write: "
            << static_cast<int>((1 - config.read_ratio) * 100) << "%)\n";
  std::cout << "Index entries: " << config.index_entries << "\n";
  std::cout << "Hotspot ratio: " << config.hotspot_ratio << " ("
            << static_cast<int>(config.hotspot_ratio * 100) << "% hot entries)\n";
  if (config.max_bandwidth_mbps > 0) {
    std::cout << "Max bandwidth: " << config.max_bandwidth_mbps << " MB/s\n";
  }
  if (config.enable_numa) {
    std::cout << "NUMA node: " << config.numa_node << "\n";
  }
  std::cout << "Access pattern: Indexed (simulating database/hash table access)\n";
  std::cout << "========================================================\n\n";

  // Generate index table
  std::cout << "Generating index table with hotspot distribution...\n";
  std::vector<size_t> index_table = generate_index_table(config.index_entries, 
                                                        total_blocks, 
                                                        config.hotspot_ratio);

  // Allocate memory buffer on specified NUMA node
  void *buffer = nullptr;
  if (config.enable_numa) {
    buffer = numa_alloc_onnode(config.buffer_size, config.numa_node);
    if (!buffer) {
      std::cerr << "Failed to allocate memory on NUMA node " << config.numa_node
                << ": " << strerror(errno) << "\n";
      return 1;
    }
  } else {
    buffer = std::aligned_alloc(4096, config.buffer_size);
    if (!buffer) {
      std::cerr << "Failed to allocate memory: " << strerror(errno) << "\n";
      return 1;
    }
  }

  // Initialize buffer
  std::memset(buffer, 0, config.buffer_size);

  // Create rate limiter
  std::unique_ptr<RateLimiter> rate_limiter;
  if (config.max_bandwidth_mbps > 0) {
    rate_limiter = std::make_unique<RateLimiter>(config.max_bandwidth_mbps);
  }

  // Create threads and statistics
  std::vector<std::thread> threads;
  std::vector<ThreadStats> thread_stats(config.num_threads);
  std::atomic<bool> stop_flag(false);

  // Start benchmark
  auto start_time = std::chrono::steady_clock::now();

  // Launch threads
  for (int i = 0; i < config.num_threads; ++i) {
    threads.emplace_back(indexed_access_thread, buffer, config.buffer_size,
                        config.block_size, std::ref(index_table),
                        std::ref(stop_flag), std::ref(thread_stats[i]), 
                        rate_limiter.get(), i, config.read_ratio,
                        config.numa_node, config.enable_numa);
  }

  // Run for specified duration
  std::this_thread::sleep_for(std::chrono::seconds(config.duration));

  // Stop threads
  stop_flag.store(true);
  for (auto &t : threads) {
    t.join();
  }

  auto end_time = std::chrono::steady_clock::now();
  auto duration = std::chrono::duration_cast<std::chrono::milliseconds>(
                     end_time - start_time).count() / 1000.0;

  // Calculate total statistics
  size_t total_bytes = 0;
  size_t total_operations = 0;
  size_t total_reads = 0;
  size_t total_writes = 0;
  size_t total_cache_hits = 0;
  size_t total_cache_misses = 0;

  std::cout << "\n=== Per-Thread Statistics ===\n";
  for (int i = 0; i < config.num_threads; ++i) {
    const auto &stats = thread_stats[i];
    double thread_bandwidth = (stats.bytes_processed / (1024.0 * 1024.0)) / duration;
    double thread_iops = stats.operations / duration;
    double cache_hit_rate = (stats.cache_hits + stats.cache_misses) > 0 ?
                           static_cast<double>(stats.cache_hits) / 
                           (stats.cache_hits + stats.cache_misses) * 100 : 0;
    
    std::cout << "Thread " << i << ": "
              << thread_bandwidth << " MB/s, "
              << thread_iops << " IOPS, "
              << "Reads: " << stats.reads << ", "
              << "Writes: " << stats.writes << ", "
              << "Cache hit rate: " << cache_hit_rate << "%\n";

    total_bytes += stats.bytes_processed;
    total_operations += stats.operations;
    total_reads += stats.reads;
    total_writes += stats.writes;
    total_cache_hits += stats.cache_hits;
    total_cache_misses += stats.cache_misses;
  }

  // Print overall results
  double total_bandwidth = (total_bytes / (1024.0 * 1024.0)) / duration;
  double total_iops = total_operations / duration;
  double actual_read_ratio = total_operations > 0 ? 
                            static_cast<double>(total_reads) / total_operations : 0;
  double overall_cache_hit_rate = (total_cache_hits + total_cache_misses) > 0 ?
                                 static_cast<double>(total_cache_hits) / 
                                 (total_cache_hits + total_cache_misses) * 100 : 0;

  std::cout << "\n=== Overall Results ===\n";
  std::cout << "Total bandwidth: " << total_bandwidth << " MB/s\n";
  std::cout << "Total IOPS: " << total_iops << "\n";
  std::cout << "Total operations: " << total_operations << "\n";
  std::cout << "Total reads: " << total_reads << " ("
            << (actual_read_ratio * 100) << "%)\n";
  std::cout << "Total writes: " << total_writes << " ("
            << ((1 - actual_read_ratio) * 100) << "%)\n";
  std::cout << "Overall cache hit rate: " << overall_cache_hit_rate << "%\n";
  std::cout << "Actual duration: " << duration << " seconds\n";

  // Cleanup
  if (config.enable_numa) {
    numa_free(buffer, config.buffer_size);
  } else {
    std::free(buffer);
  }

  return 0;
}