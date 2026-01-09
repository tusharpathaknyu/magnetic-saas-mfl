#!/usr/bin/env python3
"""
Magnetic Fingerprint Collector - Live Visualization & Recording

Usage:
    python collect.py --state idle --duration 120
    python collect.py --port /dev/tty.usbserial-0001 --state high --duration 60

Features:
    - Live plotting of Hall sensor signal
    - Rolling statistics (mean, std)
    - Optional FFT display
    - Automatic file saving with timestamps
"""

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path
from collections import deque
from threading import Thread, Event

import serial
import serial.tools.list_ports
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation

# ============== CONFIGURATION ==============
DEFAULT_BAUD = 115200
DEFAULT_SAMPLE_RATE = 500  # Expected from ESP32
PLOT_WINDOW_SEC = 5  # Seconds of data to show in live plot
ROLLING_WINDOW = 100  # Samples for rolling stats
FFT_WINDOW = 512  # Samples for FFT


class MagneticCollector:
    """Collects and visualizes magnetic fingerprint data."""
    
    def __init__(self, port: str, baud: int = DEFAULT_BAUD, sample_rate: int = DEFAULT_SAMPLE_RATE):
        self.port = port
        self.baud = baud
        self.sample_rate = sample_rate
        self.buffer_size = PLOT_WINDOW_SEC * sample_rate
        
        # Data buffers (thread-safe with deque)
        self.timestamps = deque(maxlen=self.buffer_size)
        self.values = deque(maxlen=self.buffer_size)
        self.raw_lines = []  # All lines for saving
        
        # Rolling stats
        self.rolling_mean = deque(maxlen=self.buffer_size)
        self.rolling_std = deque(maxlen=self.buffer_size)
        
        # State
        self.serial_conn = None
        self.running = Event()
        self.reader_thread = None
        self.start_time = None
        self.sample_count = 0
        
    def find_esp32_port(self) -> str:
        """Auto-detect ESP32 serial port."""
        ports = serial.tools.list_ports.comports()
        
        # Common ESP32 identifiers
        esp32_keywords = ['CP210', 'CH340', 'FTDI', 'USB Serial', 'Silicon Labs', 'usbserial']
        
        for port in ports:
            desc = f"{port.description} {port.manufacturer or ''}"
            if any(kw.lower() in desc.lower() for kw in esp32_keywords):
                return port.device
                
        # Fallback: return first available port
        if ports:
            return ports[0].device
            
        raise RuntimeError("No serial ports found. Is ESP32 connected?")
    
    def connect(self):
        """Connect to ESP32."""
        if not self.port:
            self.port = self.find_esp32_port()
            print(f"Auto-detected port: {self.port}")
        
        self.serial_conn = serial.Serial(
            self.port, 
            self.baud, 
            timeout=0.1
        )
        time.sleep(2)  # Wait for ESP32 to reset
        
        # Clear any startup messages
        self.serial_conn.reset_input_buffer()
        
        # Send START command
        self.serial_conn.write(b"START\n")
        print(f"Connected to {self.port} @ {self.baud} baud")
        
    def disconnect(self):
        """Disconnect from ESP32."""
        if self.serial_conn:
            self.serial_conn.write(b"STOP\n")
            time.sleep(0.1)
            self.serial_conn.close()
            self.serial_conn = None
            
    def _reader_loop(self):
        """Background thread that reads serial data."""
        while self.running.is_set():
            try:
                if self.serial_conn and self.serial_conn.in_waiting:
                    line = self.serial_conn.readline().decode('utf-8', errors='ignore').strip()
                    
                    # Skip comments/headers
                    if line.startswith('#') or not line:
                        continue
                    
                    # Parse CSV: timestamp_us,adc_raw
                    parts = line.split(',')
                    if len(parts) >= 2:
                        try:
                            ts = int(parts[0])
                            val = int(parts[1])
                            
                            self.timestamps.append(ts)
                            self.values.append(val)
                            self.raw_lines.append(line)
                            self.sample_count += 1
                            
                            # Calculate rolling stats
                            if len(self.values) >= ROLLING_WINDOW:
                                recent = list(self.values)[-ROLLING_WINDOW:]
                                self.rolling_mean.append(np.mean(recent))
                                self.rolling_std.append(np.std(recent))
                            else:
                                vals = list(self.values)
                                self.rolling_mean.append(np.mean(vals) if vals else 0)
                                self.rolling_std.append(np.std(vals) if vals else 0)
                                
                        except ValueError:
                            pass  # Skip malformed lines
                            
            except Exception as e:
                if self.running.is_set():
                    print(f"Reader error: {e}")
                    
    def start_reading(self):
        """Start background reading thread."""
        self.running.set()
        self.start_time = time.time()
        self.reader_thread = Thread(target=self._reader_loop, daemon=True)
        self.reader_thread.start()
        
    def stop_reading(self):
        """Stop background reading thread."""
        self.running.clear()
        if self.reader_thread:
            self.reader_thread.join(timeout=1)
            
    def save_data(self, state: str, output_dir: Path):
        """Save collected data to CSV file."""
        output_dir.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_{state}.csv"
        filepath = output_dir / filename
        
        with open(filepath, 'w') as f:
            f.write("timestamp_us,adc_raw\n")
            for line in self.raw_lines:
                f.write(line + "\n")
                
        print(f"\nSaved {len(self.raw_lines)} samples to: {filepath}")
        return filepath


def run_live_plot(collector: MagneticCollector, duration: float, state: str, show_fft: bool = False):
    """Run live visualization with matplotlib."""
    
    # Setup figure
    if show_fft:
        fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(12, 9))
    else:
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 7))
        ax3 = None
    
    fig.suptitle(f'Magnetic Fingerprint - State: {state}', fontsize=14, fontweight='bold')
    
    # Raw signal plot
    line_raw, = ax1.plot([], [], 'b-', linewidth=0.8, label='Raw ADC')
    line_mean, = ax1.plot([], [], 'r-', linewidth=1.5, label='Rolling Mean')
    ax1.set_ylabel('ADC Value (0-4095)')
    ax1.set_xlabel('Sample')
    ax1.legend(loc='upper right')
    ax1.set_title('Raw Hall Sensor Signal')
    ax1.grid(True, alpha=0.3)
    
    # Rolling std plot
    line_std, = ax2.plot([], [], 'g-', linewidth=1.0)
    ax2.set_ylabel('Std Dev')
    ax2.set_xlabel('Sample')
    ax2.set_title('Rolling Standard Deviation (Signal Variability)')
    ax2.grid(True, alpha=0.3)
    
    # FFT plot
    if ax3:
        line_fft, = ax3.plot([], [], 'm-', linewidth=0.8)
        ax3.set_ylabel('Magnitude')
        ax3.set_xlabel('Frequency (Hz)')
        ax3.set_title('FFT Spectrum')
        ax3.grid(True, alpha=0.3)
    
    # Status text
    status_text = ax1.text(0.02, 0.95, '', transform=ax1.transAxes, 
                           fontsize=10, verticalalignment='top',
                           bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))
    
    start_time = time.time()
    
    def update(frame):
        elapsed = time.time() - start_time
        remaining = max(0, duration - elapsed)
        
        # Get current data
        vals = list(collector.values)
        means = list(collector.rolling_mean)
        stds = list(collector.rolling_std)
        
        if vals:
            x = np.arange(len(vals))
            
            # Update raw signal
            line_raw.set_data(x, vals)
            ax1.set_xlim(0, len(vals))
            ax1.set_ylim(min(vals) - 50, max(vals) + 50)
            
            # Update rolling mean
            if means:
                line_mean.set_data(np.arange(len(means)), means)
            
            # Update rolling std
            if stds:
                x_std = np.arange(len(stds))
                line_std.set_data(x_std, stds)
                ax2.set_xlim(0, len(stds))
                if max(stds) > 0:
                    ax2.set_ylim(0, max(stds) * 1.2)
            
            # Update FFT
            if ax3 and len(vals) >= FFT_WINDOW:
                recent = np.array(vals[-FFT_WINDOW:])
                fft = np.abs(np.fft.rfft(recent - np.mean(recent)))
                freqs = np.fft.rfftfreq(FFT_WINDOW, 1.0 / collector.sample_rate)
                line_fft.set_data(freqs, fft)
                ax3.set_xlim(0, collector.sample_rate / 2)
                ax3.set_ylim(0, max(fft) * 1.1 if max(fft) > 0 else 1)
        
        # Update status
        rate = collector.sample_count / elapsed if elapsed > 0 else 0
        status_text.set_text(
            f'Samples: {collector.sample_count} | '
            f'Rate: {rate:.1f} Hz | '
            f'Time: {elapsed:.1f}s / {duration:.0f}s | '
            f'Remaining: {remaining:.1f}s'
        )
        
        # Check if done
        if elapsed >= duration:
            plt.close(fig)
            
        return [line_raw, line_mean, line_std, status_text] + ([line_fft] if ax3 else [])
    
    # Run animation
    ani = FuncAnimation(fig, update, interval=100, blit=False, cache_frame_data=False)
    plt.tight_layout()
    plt.show()


def main():
    parser = argparse.ArgumentParser(
        description='Magnetic Fingerprint Collector',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
    python collect.py --state idle --duration 120
    python collect.py --port /dev/tty.usbserial-0001 --state high
    python collect.py --state medium --fft --duration 60
        '''
    )
    parser.add_argument('--port', '-p', type=str, default=None,
                        help='Serial port (auto-detect if not specified)')
    parser.add_argument('--baud', '-b', type=int, default=DEFAULT_BAUD,
                        help=f'Baud rate (default: {DEFAULT_BAUD})')
    parser.add_argument('--state', '-s', type=str, required=True,
                        help='State label (e.g., idle, medium, high)')
    parser.add_argument('--duration', '-d', type=float, default=120,
                        help='Recording duration in seconds (default: 120)')
    parser.add_argument('--output', '-o', type=str, default='../data',
                        help='Output directory (default: ../data)')
    parser.add_argument('--fft', action='store_true',
                        help='Show FFT plot')
    parser.add_argument('--sample-rate', type=int, default=DEFAULT_SAMPLE_RATE,
                        help=f'Expected sample rate in Hz (default: {DEFAULT_SAMPLE_RATE})')
    
    args = parser.parse_args()
    
    # Setup output directory
    script_dir = Path(__file__).parent
    output_dir = script_dir / args.output / args.state
    
    # Create collector
    collector = MagneticCollector(
        port=args.port,
        baud=args.baud,
        sample_rate=args.sample_rate
    )
    
    try:
        print(f"\n{'='*50}")
        print(f"  Magnetic Fingerprint Collector")
        print(f"  State: {args.state}")
        print(f"  Duration: {args.duration}s")
        print(f"{'='*50}\n")
        
        # Connect and start
        collector.connect()
        collector.start_reading()
        
        # Run live plot
        print("Starting live visualization...")
        print("Close the plot window to stop early.\n")
        
        run_live_plot(collector, args.duration, args.state, show_fft=args.fft)
        
    except KeyboardInterrupt:
        print("\nInterrupted by user.")
    except Exception as e:
        print(f"\nError: {e}")
        sys.exit(1)
    finally:
        # Cleanup
        collector.stop_reading()
        collector.disconnect()
        
        # Save data
        if collector.raw_lines:
            collector.save_data(args.state, output_dir)
        else:
            print("No data collected.")


if __name__ == '__main__':
    main()

