#!/usr/bin/env python3

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

# Set style
plt.style.use('seaborn-v0_8-darkgrid')
sns.set_palette("husl")

# Create output directory
output_dir = Path("comprehensive_figures")
output_dir.mkdir(exist_ok=True)

def load_latest_data():
    """Load the latest benchmark data files"""
    pattern_data = pd.read_csv('pattern_benchmark_results/pattern_comparison.csv')
    thread_data = pd.read_csv('pattern_benchmark_results/thread_scaling.csv')
    indexed_data = pd.read_csv('pattern_benchmark_results/indexed_parameters.csv')
    skiplist_data = pd.read_csv('pattern_benchmark_results/skiplist_parameters.csv')
    
    return pattern_data, thread_data, indexed_data, skiplist_data

def plot_bandwidth_by_pattern(data, output_dir):
    """Plot bandwidth comparison across different patterns"""
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    
    # Total bandwidth by pattern and read ratio
    ax = axes[0, 0]
    for pattern in data['pattern'].unique():
        pattern_data = data[data['pattern'] == pattern]
        ax.plot(pattern_data['read_ratio'], pattern_data['total_bandwidth']/1000, 
                marker='o', label=pattern.capitalize(), linewidth=2)
    ax.set_xlabel('Read Ratio')
    ax.set_ylabel('Total Bandwidth (GB/s)')
    ax.set_title('Total Bandwidth by Pattern and Read Ratio')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # CXL bandwidth by pattern
    ax = axes[0, 1]
    for pattern in data['pattern'].unique():
        pattern_data = data[data['pattern'] == pattern]
        ax.plot(pattern_data['read_ratio'], pattern_data['cxl_total_bandwidth'], 
                marker='s', label=pattern.capitalize(), linewidth=2)
    ax.set_xlabel('Read Ratio')
    ax.set_ylabel('CXL Bandwidth (MB/s)')
    ax.set_title('CXL Memory Bandwidth by Pattern')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # System bandwidth by pattern
    ax = axes[1, 0]
    for pattern in data['pattern'].unique():
        pattern_data = data[data['pattern'] == pattern]
        ax.plot(pattern_data['read_ratio'], pattern_data['system_total_bandwidth']/1000, 
                marker='^', label=pattern.capitalize(), linewidth=2)
    ax.set_xlabel('Read Ratio')
    ax.set_ylabel('System Bandwidth (GB/s)')
    ax.set_title('System Memory Bandwidth by Pattern')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # IOPS by pattern
    ax = axes[1, 1]
    for pattern in data['pattern'].unique():
        pattern_data = data[data['pattern'] == pattern]
        ax.plot(pattern_data['read_ratio'], pattern_data['total_iops']/1e6, 
                marker='d', label=pattern.capitalize(), linewidth=2)
    ax.set_xlabel('Read Ratio')
    ax.set_ylabel('IOPS (Millions)')
    ax.set_title('IOPS by Pattern and Read Ratio')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(output_dir / 'pattern_comparison.png', dpi=300, bbox_inches='tight')
    plt.close()

def plot_thread_scaling(data, output_dir):
    """Plot thread scaling analysis"""
    fig, axes = plt.subplots(2, 3, figsize=(18, 12))
    
    # Bandwidth scaling
    ax = axes[0, 0]
    for pattern in data['pattern'].unique():
        pattern_data = data[data['pattern'] == pattern]
        grouped = pattern_data.groupby('threads')['total_bandwidth'].mean()
        ax.plot(grouped.index, grouped.values/1000, marker='o', label=pattern.capitalize(), linewidth=2)
    ax.set_xlabel('Number of Threads')
    ax.set_ylabel('Total Bandwidth (GB/s)')
    ax.set_title('Bandwidth Scaling with Thread Count')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # CXL bandwidth scaling
    ax = axes[0, 1]
    for pattern in data['pattern'].unique():
        pattern_data = data[data['pattern'] == pattern]
        grouped = pattern_data.groupby('threads')['cxl_total_bandwidth'].mean()
        ax.plot(grouped.index, grouped.values, marker='s', label=pattern.capitalize(), linewidth=2)
    ax.set_xlabel('Number of Threads')
    ax.set_ylabel('CXL Bandwidth (MB/s)')
    ax.set_title('CXL Bandwidth Scaling')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # Efficiency (bandwidth per thread)
    ax = axes[0, 2]
    for pattern in data['pattern'].unique():
        pattern_data = data[data['pattern'] == pattern]
        pattern_data['efficiency'] = pattern_data['total_bandwidth'] / pattern_data['threads']
        grouped = pattern_data.groupby('threads')['efficiency'].mean()
        ax.plot(grouped.index, grouped.values/1000, marker='^', label=pattern.capitalize(), linewidth=2)
    ax.set_xlabel('Number of Threads')
    ax.set_ylabel('Bandwidth per Thread (GB/s)')
    ax.set_title('Thread Efficiency')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # IOPS scaling
    ax = axes[1, 0]
    for pattern in data['pattern'].unique():
        pattern_data = data[data['pattern'] == pattern]
        grouped = pattern_data.groupby('threads')['total_iops'].mean()
        ax.plot(grouped.index, grouped.values/1e6, marker='d', label=pattern.capitalize(), linewidth=2)
    ax.set_xlabel('Number of Threads')
    ax.set_ylabel('IOPS (Millions)')
    ax.set_title('IOPS Scaling with Thread Count')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # Speedup
    ax = axes[1, 1]
    for pattern in data['pattern'].unique():
        pattern_data = data[data['pattern'] == pattern]
        grouped = pattern_data.groupby('threads')['total_bandwidth'].mean()
        baseline = grouped.iloc[0] if len(grouped) > 0 else 1
        speedup = grouped / baseline
        ax.plot(speedup.index, speedup.values, marker='h', label=pattern.capitalize(), linewidth=2)
    ax.plot([1, data['threads'].max()], [1, data['threads'].max()], 'k--', alpha=0.5, label='Linear')
    ax.set_xlabel('Number of Threads')
    ax.set_ylabel('Speedup')
    ax.set_title('Speedup vs Thread Count')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # CXL vs System bandwidth ratio
    ax = axes[1, 2]
    for pattern in data['pattern'].unique():
        pattern_data = data[data['pattern'] == pattern]
        pattern_data['cxl_ratio'] = pattern_data['cxl_total_bandwidth'] / (pattern_data['system_total_bandwidth'] + 1)
        grouped = pattern_data.groupby('threads')['cxl_ratio'].mean()
        ax.plot(grouped.index, grouped.values, marker='*', label=pattern.capitalize(), linewidth=2)
    ax.set_xlabel('Number of Threads')
    ax.set_ylabel('CXL/System Bandwidth Ratio')
    ax.set_title('CXL vs System Memory Usage')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(output_dir / 'thread_scaling_analysis.png', dpi=300, bbox_inches='tight')
    plt.close()

def plot_indexed_analysis(data, output_dir):
    """Analyze indexed access patterns"""
    fig, axes = plt.subplots(2, 3, figsize=(18, 12))
    
    # Bandwidth vs index entries
    ax = axes[0, 0]
    for hotspot in data['hotspot_ratio'].unique():
        hotspot_data = data[data['hotspot_ratio'] == hotspot]
        ax.scatter(hotspot_data['index_entries'], hotspot_data['total_bandwidth']/1000, 
                  label=f'Hotspot {hotspot:.1%}', s=100, alpha=0.7)
    ax.set_xlabel('Index Entries')
    ax.set_ylabel('Total Bandwidth (GB/s)')
    ax.set_title('Bandwidth vs Index Size')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # Cache hit rate impact
    ax = axes[0, 1]
    scatter = ax.scatter(data['cache_hit_rate'], data['total_bandwidth']/1000, 
                        c=data['hotspot_ratio'], cmap='viridis', s=100, alpha=0.7)
    ax.set_xlabel('Cache Hit Rate')
    ax.set_ylabel('Total Bandwidth (GB/s)')
    ax.set_title('Impact of Cache Hit Rate')
    plt.colorbar(scatter, ax=ax, label='Hotspot Ratio')
    ax.grid(True, alpha=0.3)
    
    # Hotspot ratio effect
    ax = axes[0, 2]
    for entries in data['index_entries'].unique():
        entries_data = data[data['index_entries'] == entries]
        ax.plot(entries_data['hotspot_ratio'], entries_data['total_bandwidth']/1000, 
                marker='o', label=f'{int(entries)} entries', linewidth=2)
    ax.set_xlabel('Hotspot Ratio')
    ax.set_ylabel('Total Bandwidth (GB/s)')
    ax.set_title('Hotspot Ratio Impact')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # CXL bandwidth analysis
    ax = axes[1, 0]
    for entries in data['index_entries'].unique():
        entries_data = data[data['index_entries'] == entries]
        ax.plot(entries_data['hotspot_ratio'], entries_data['cxl_total_bandwidth'], 
                marker='s', label=f'{int(entries)} entries', linewidth=2)
    ax.set_xlabel('Hotspot Ratio')
    ax.set_ylabel('CXL Bandwidth (MB/s)')
    ax.set_title('CXL Bandwidth vs Hotspot Ratio')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # IOPS analysis
    ax = axes[1, 1]
    for hotspot in data['hotspot_ratio'].unique():
        hotspot_data = data[data['hotspot_ratio'] == hotspot]
        ax.scatter(hotspot_data['index_entries'], hotspot_data['total_iops']/1e6, 
                  label=f'Hotspot {hotspot:.1%}', s=100, alpha=0.7)
    ax.set_xlabel('Index Entries')
    ax.set_ylabel('IOPS (Millions)')
    ax.set_title('IOPS vs Index Size')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # 3D surface plot preparation
    ax = axes[1, 2]
    pivot = data.pivot_table(values='total_bandwidth', 
                             index='hotspot_ratio', 
                             columns='index_entries', 
                             aggfunc='mean')
    im = ax.imshow(pivot.values/1000, aspect='auto', cmap='YlOrRd')
    ax.set_xticks(range(len(pivot.columns)))
    ax.set_xticklabels([f'{int(x)}' for x in pivot.columns])
    ax.set_yticks(range(len(pivot.index)))
    ax.set_yticklabels([f'{x:.1%}' for x in pivot.index])
    ax.set_xlabel('Index Entries')
    ax.set_ylabel('Hotspot Ratio')
    ax.set_title('Bandwidth Heatmap (GB/s)')
    plt.colorbar(im, ax=ax, label='Bandwidth (GB/s)')
    
    plt.tight_layout()
    plt.savefig(output_dir / 'indexed_pattern_analysis.png', dpi=300, bbox_inches='tight')
    plt.close()

def plot_skiplist_analysis(data, output_dir):
    """Analyze skiplist access patterns"""
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    
    # Bandwidth vs skip distance
    ax = axes[0, 0]
    for read_ratio in sorted(data['read_ratio'].unique()):
        ratio_data = data[data['read_ratio'] == read_ratio]
        ax.plot(ratio_data['skip_distance'], ratio_data['total_bandwidth']/1000, 
                marker='o', label=f'Read {read_ratio:.0%}', linewidth=2)
    ax.set_xlabel('Skip Distance')
    ax.set_ylabel('Total Bandwidth (GB/s)')
    ax.set_title('Bandwidth vs Skip Distance')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # CXL bandwidth vs skip distance
    ax = axes[0, 1]
    for read_ratio in sorted(data['read_ratio'].unique()):
        ratio_data = data[data['read_ratio'] == read_ratio]
        ax.plot(ratio_data['skip_distance'], ratio_data['cxl_total_bandwidth'], 
                marker='s', label=f'Read {read_ratio:.0%}', linewidth=2)
    ax.set_xlabel('Skip Distance')
    ax.set_ylabel('CXL Bandwidth (MB/s)')
    ax.set_title('CXL Bandwidth vs Skip Distance')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # IOPS vs skip distance
    ax = axes[1, 0]
    for read_ratio in sorted(data['read_ratio'].unique()):
        ratio_data = data[data['read_ratio'] == read_ratio]
        ax.plot(ratio_data['skip_distance'], ratio_data['total_iops']/1e6, 
                marker='^', label=f'Read {read_ratio:.0%}', linewidth=2)
    ax.set_xlabel('Skip Distance')
    ax.set_ylabel('IOPS (Millions)')
    ax.set_title('IOPS vs Skip Distance')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # Efficiency (bandwidth per skip distance)
    ax = axes[1, 1]
    for read_ratio in sorted(data['read_ratio'].unique()):
        ratio_data = data[data['read_ratio'] == read_ratio]
        ratio_data['efficiency'] = ratio_data['total_bandwidth'] / ratio_data['skip_distance']
        ax.plot(ratio_data['skip_distance'], ratio_data['efficiency']/1000, 
                marker='d', label=f'Read {read_ratio:.0%}', linewidth=2)
    ax.set_xlabel('Skip Distance')
    ax.set_ylabel('Bandwidth Efficiency (GB/s per distance)')
    ax.set_title('Access Efficiency vs Skip Distance')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(output_dir / 'skiplist_pattern_analysis.png', dpi=300, bbox_inches='tight')
    plt.close()

def plot_comprehensive_heatmaps(pattern_data, output_dir):
    """Create comprehensive heatmaps for pattern analysis"""
    fig, axes = plt.subplots(2, 3, figsize=(18, 12))
    
    patterns = pattern_data['pattern'].unique()
    metrics = ['total_bandwidth', 'cxl_total_bandwidth', 'system_total_bandwidth', 
               'total_iops', 'total_operations', 'actual_read_ratio']
    titles = ['Total Bandwidth (GB/s)', 'CXL Bandwidth (MB/s)', 'System Bandwidth (GB/s)',
              'IOPS (Millions)', 'Total Operations (Millions)', 'Actual Read Ratio']
    scales = [1000, 1, 1000, 1e6, 1e6, 1]
    
    for idx, (metric, title, scale) in enumerate(zip(metrics, titles, scales)):
        ax = axes[idx // 3, idx % 3]
        pivot = pattern_data.pivot_table(values=metric, 
                                         index='pattern', 
                                         columns='read_ratio', 
                                         aggfunc='mean')
        im = ax.imshow(pivot.values/scale, aspect='auto', cmap='RdYlBu_r')
        ax.set_xticks(range(len(pivot.columns)))
        ax.set_xticklabels([f'{x:.0%}' for x in pivot.columns], rotation=45)
        ax.set_yticks(range(len(pivot.index)))
        ax.set_yticklabels(pivot.index)
        ax.set_xlabel('Read Ratio')
        ax.set_ylabel('Pattern')
        ax.set_title(title)
        plt.colorbar(im, ax=ax)
    
    plt.tight_layout()
    plt.savefig(output_dir / 'pattern_heatmaps.png', dpi=300, bbox_inches='tight')
    plt.close()

def plot_performance_summary(pattern_data, output_dir):
    """Create a comprehensive performance summary"""
    fig = plt.figure(figsize=(20, 16))
    
    # Create a 3x3 grid
    gs = fig.add_gridspec(3, 3, hspace=0.3, wspace=0.3)
    
    # Get unique patterns
    patterns = pattern_data['pattern'].unique()
    
    # 1. Bandwidth comparison bar chart
    ax1 = fig.add_subplot(gs[0, :2])
    pattern_means = pattern_data.groupby('pattern')['total_bandwidth'].mean()/1000
    colors = sns.color_palette("husl", len(pattern_means))
    bars = ax1.bar(pattern_means.index, pattern_means.values, color=colors)
    ax1.set_xlabel('Pattern')
    ax1.set_ylabel('Average Bandwidth (GB/s)')
    ax1.set_title('Average Bandwidth by Pattern')
    ax1.grid(True, alpha=0.3)
    for bar, val in zip(bars, pattern_means.values):
        ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5,
                f'{val:.1f}', ha='center', va='bottom')
    
    # 2. Read ratio impact
    ax2 = fig.add_subplot(gs[0, 2])
    for pattern in patterns:
        p_data = pattern_data[pattern_data['pattern'] == pattern]
        ax2.plot(p_data['read_ratio'], p_data['total_bandwidth']/1000, 
                marker='o', label=pattern.capitalize(), alpha=0.7)
    ax2.set_xlabel('Read Ratio')
    ax2.set_ylabel('Bandwidth (GB/s)')
    ax2.set_title('Read Ratio Impact')
    ax2.legend(fontsize=8)
    ax2.grid(True, alpha=0.3)
    
    # 3. CXL vs System bandwidth
    ax3 = fig.add_subplot(gs[1, 0])
    cxl_means = pattern_data.groupby('pattern')['cxl_total_bandwidth'].mean()
    system_means = pattern_data.groupby('pattern')['system_total_bandwidth'].mean()/1000
    x = np.arange(len(patterns))
    width = 0.35
    ax3.bar(x - width/2, cxl_means, width, label='CXL (MB/s)', color='coral')
    ax3.bar(x + width/2, system_means, width, label='System (GB/s)', color='skyblue')
    ax3.set_xlabel('Pattern')
    ax3.set_ylabel('Bandwidth')
    ax3.set_title('CXL vs System Memory')
    ax3.set_xticks(x)
    ax3.set_xticklabels(patterns, rotation=45)
    ax3.legend()
    ax3.grid(True, alpha=0.3)
    
    # 4. IOPS comparison
    ax4 = fig.add_subplot(gs[1, 1])
    iops_means = pattern_data.groupby('pattern')['total_iops'].mean()/1e6
    bars = ax4.bar(iops_means.index, iops_means.values, color=colors)
    ax4.set_xlabel('Pattern')
    ax4.set_ylabel('IOPS (Millions)')
    ax4.set_title('Average IOPS by Pattern')
    ax4.grid(True, alpha=0.3)
    for bar, val in zip(bars, iops_means.values):
        ax4.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.2,
                f'{val:.1f}', ha='center', va='bottom')
    
    # 5. Operations distribution
    ax5 = fig.add_subplot(gs[1, 2])
    ops_data = pattern_data.groupby('pattern')[['total_reads', 'total_writes']].mean()/1e6
    ops_data.plot(kind='bar', stacked=True, ax=ax5, color=['lightgreen', 'lightcoral'])
    ax5.set_xlabel('Pattern')
    ax5.set_ylabel('Operations (Millions)')
    ax5.set_title('Read/Write Operations Distribution')
    ax5.legend(['Reads', 'Writes'])
    ax5.grid(True, alpha=0.3)
    ax5.set_xticklabels(ax5.get_xticklabels(), rotation=45)
    
    # 6. Efficiency metrics
    ax6 = fig.add_subplot(gs[2, 0])
    pattern_data['bandwidth_per_op'] = pattern_data['total_bandwidth'] / (pattern_data['total_operations']/1e6)
    efficiency = pattern_data.groupby('pattern')['bandwidth_per_op'].mean()
    bars = ax6.bar(efficiency.index, efficiency.values, color=colors)
    ax6.set_xlabel('Pattern')
    ax6.set_ylabel('MB per Million Ops')
    ax6.set_title('Bandwidth Efficiency')
    ax6.grid(True, alpha=0.3)
    
    # 7. CXL utilization
    ax7 = fig.add_subplot(gs[2, 1])
    pattern_data['cxl_utilization'] = pattern_data['cxl_total_bandwidth'] / (
        pattern_data['cxl_total_bandwidth'] + pattern_data['system_total_bandwidth'])
    util_data = pattern_data.groupby('pattern')['cxl_utilization'].mean() * 100
    bars = ax7.bar(util_data.index, util_data.values, color=colors)
    ax7.set_xlabel('Pattern')
    ax7.set_ylabel('CXL Utilization (%)')
    ax7.set_title('CXL Memory Utilization')
    ax7.grid(True, alpha=0.3)
    
    # 8. Performance stability (std deviation)
    ax8 = fig.add_subplot(gs[2, 2])
    stability = pattern_data.groupby('pattern')['total_bandwidth'].std()/1000
    bars = ax8.bar(stability.index, stability.values, color=colors)
    ax8.set_xlabel('Pattern')
    ax8.set_ylabel('Bandwidth Std Dev (GB/s)')
    ax8.set_title('Performance Stability')
    ax8.grid(True, alpha=0.3)
    
    plt.suptitle('Comprehensive Performance Summary', fontsize=16, y=1.02)
    plt.tight_layout()
    plt.savefig(output_dir / 'performance_summary.png', dpi=300, bbox_inches='tight')
    plt.close()

def plot_read_write_analysis(pattern_data, output_dir):
    """Analyze read vs write performance"""
    fig, axes = plt.subplots(2, 3, figsize=(18, 12))
    
    # Read bandwidth
    ax = axes[0, 0]
    for pattern in pattern_data['pattern'].unique():
        p_data = pattern_data[pattern_data['pattern'] == pattern]
        ax.plot(p_data['read_ratio'], p_data['cxl_read_bandwidth'], 
                marker='o', label=pattern.capitalize(), linewidth=2)
    ax.set_xlabel('Read Ratio')
    ax.set_ylabel('CXL Read Bandwidth (MB/s)')
    ax.set_title('CXL Read Bandwidth by Pattern')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # Write bandwidth
    ax = axes[0, 1]
    for pattern in pattern_data['pattern'].unique():
        p_data = pattern_data[pattern_data['pattern'] == pattern]
        ax.plot(p_data['read_ratio'], p_data['cxl_write_bandwidth'], 
                marker='s', label=pattern.capitalize(), linewidth=2)
    ax.set_xlabel('Read Ratio')
    ax.set_ylabel('CXL Write Bandwidth (MB/s)')
    ax.set_title('CXL Write Bandwidth by Pattern')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # Read vs Write efficiency
    ax = axes[0, 2]
    for pattern in pattern_data['pattern'].unique():
        p_data = pattern_data[pattern_data['pattern'] == pattern]
        p_data['read_write_ratio'] = p_data['cxl_read_bandwidth'] / (p_data['cxl_write_bandwidth'] + 1)
        ax.plot(p_data['read_ratio'], p_data['read_write_ratio'], 
                marker='^', label=pattern.capitalize(), linewidth=2)
    ax.set_xlabel('Read Ratio')
    ax.set_ylabel('Read/Write Bandwidth Ratio')
    ax.set_title('Read vs Write Efficiency')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # System read bandwidth
    ax = axes[1, 0]
    for pattern in pattern_data['pattern'].unique():
        p_data = pattern_data[pattern_data['pattern'] == pattern]
        ax.plot(p_data['read_ratio'], p_data['system_read_bandwidth']/1000, 
                marker='d', label=pattern.capitalize(), linewidth=2)
    ax.set_xlabel('Read Ratio')
    ax.set_ylabel('System Read Bandwidth (GB/s)')
    ax.set_title('System Read Bandwidth')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # System write bandwidth
    ax = axes[1, 1]
    for pattern in pattern_data['pattern'].unique():
        p_data = pattern_data[pattern_data['pattern'] == pattern]
        ax.plot(p_data['read_ratio'], p_data['system_write_bandwidth']/1000, 
                marker='h', label=pattern.capitalize(), linewidth=2)
    ax.set_xlabel('Read Ratio')
    ax.set_ylabel('System Write Bandwidth (GB/s)')
    ax.set_title('System Write Bandwidth')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # Total operations breakdown
    ax = axes[1, 2]
    width = 0.25
    x = np.arange(len(pattern_data['pattern'].unique()))
    patterns = pattern_data['pattern'].unique()
    
    reads = pattern_data.groupby('pattern')['total_reads'].mean()/1e6
    writes = pattern_data.groupby('pattern')['total_writes'].mean()/1e6
    
    ax.bar(x - width/2, reads, width, label='Reads', color='lightgreen')
    ax.bar(x + width/2, writes, width, label='Writes', color='lightcoral')
    ax.set_xlabel('Pattern')
    ax.set_ylabel('Operations (Millions)')
    ax.set_title('Average Read/Write Operations')
    ax.set_xticks(x)
    ax.set_xticklabels(patterns, rotation=45)
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(output_dir / 'read_write_analysis.png', dpi=300, bbox_inches='tight')
    plt.close()

def main():
    print("Loading benchmark data...")
    pattern_data, thread_data, indexed_data, skiplist_data = load_latest_data()
    
    print("Creating comprehensive visualizations...")
    
    # Pattern comparison plots
    print("  - Pattern comparison plots...")
    plot_bandwidth_by_pattern(pattern_data, output_dir)
    
    # Thread scaling analysis
    print("  - Thread scaling analysis...")
    plot_thread_scaling(thread_data, output_dir)
    
    # Indexed pattern analysis
    print("  - Indexed pattern analysis...")
    plot_indexed_analysis(indexed_data, output_dir)
    
    # Skiplist pattern analysis
    print("  - Skiplist pattern analysis...")
    plot_skiplist_analysis(skiplist_data, output_dir)
    
    # Comprehensive heatmaps
    print("  - Pattern heatmaps...")
    plot_comprehensive_heatmaps(pattern_data, output_dir)
    
    # Performance summary
    print("  - Performance summary...")
    plot_performance_summary(pattern_data, output_dir)
    
    # Read/Write analysis
    print("  - Read/Write analysis...")
    plot_read_write_analysis(pattern_data, output_dir)
    
    print(f"\nAll visualizations saved to {output_dir}/")
    print("\nGenerated files:")
    for file in sorted(output_dir.glob("*.png")):
        print(f"  - {file.name}")

if __name__ == "__main__":
    main()