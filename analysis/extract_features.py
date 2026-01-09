#!/usr/bin/env python3
"""
Feature Extraction Pipeline for Magnetic Fingerprints

Extracts time-domain and frequency-domain features from collected data.
Outputs a features.csv ready for model training.

Usage:
    python extract_features.py --input ../data --output features.csv
"""

import argparse
from pathlib import Path
from typing import List, Dict, Tuple

import numpy as np
import pandas as pd
from scipy import signal, stats


# ============== CONFIGURATION ==============
WINDOW_SIZE_SEC = 1.0  # Window size in seconds
OVERLAP = 0.5  # 50% overlap
SAMPLE_RATE = 500  # Expected sample rate


def load_data_file(filepath: Path) -> Tuple[np.ndarray, np.ndarray]:
    """Load a single CSV data file."""
    df = pd.read_csv(filepath)
    timestamps = df['timestamp_us'].values
    values = df['adc_raw'].values
    return timestamps, values


def extract_time_features(window: np.ndarray) -> Dict[str, float]:
    """Extract time-domain features from a window."""
    features = {}
    
    # Basic statistics
    features['mean'] = np.mean(window)
    features['std'] = np.std(window)
    features['var'] = np.var(window)
    features['rms'] = np.sqrt(np.mean(window ** 2))
    
    # Range features
    features['min'] = np.min(window)
    features['max'] = np.max(window)
    features['peak_to_peak'] = features['max'] - features['min']
    features['range'] = features['peak_to_peak']
    
    # Shape features
    features['skewness'] = stats.skew(window)
    features['kurtosis'] = stats.kurtosis(window)
    
    # Crest factor (peak / RMS)
    if features['rms'] > 0:
        features['crest_factor'] = np.max(np.abs(window)) / features['rms']
    else:
        features['crest_factor'] = 0
    
    # Zero crossings (around mean)
    centered = window - features['mean']
    features['zero_crossings'] = np.sum(np.diff(np.sign(centered)) != 0)
    
    # Percentiles
    features['percentile_25'] = np.percentile(window, 25)
    features['percentile_50'] = np.percentile(window, 50)  # median
    features['percentile_75'] = np.percentile(window, 75)
    features['iqr'] = features['percentile_75'] - features['percentile_25']
    
    # Absolute mean deviation
    features['mad'] = np.mean(np.abs(window - features['mean']))
    
    return features


def extract_frequency_features(window: np.ndarray, sample_rate: int = SAMPLE_RATE) -> Dict[str, float]:
    """Extract frequency-domain features from a window."""
    features = {}
    
    # Remove DC component
    centered = window - np.mean(window)
    
    # Compute FFT
    n = len(centered)
    fft = np.abs(np.fft.rfft(centered))
    freqs = np.fft.rfftfreq(n, 1.0 / sample_rate)
    
    # Normalize
    fft_norm = fft / n
    
    # Total spectral energy
    features['spectral_energy'] = np.sum(fft ** 2)
    
    # Spectral centroid (center of mass of spectrum)
    if np.sum(fft) > 0:
        features['spectral_centroid'] = np.sum(freqs * fft) / np.sum(fft)
    else:
        features['spectral_centroid'] = 0
    
    # Spectral spread (variance around centroid)
    if np.sum(fft) > 0:
        features['spectral_spread'] = np.sqrt(
            np.sum(((freqs - features['spectral_centroid']) ** 2) * fft) / np.sum(fft)
        )
    else:
        features['spectral_spread'] = 0
    
    # Spectral rolloff (frequency below which 85% of energy is contained)
    cumsum = np.cumsum(fft)
    rolloff_threshold = 0.85 * cumsum[-1]
    rolloff_idx = np.searchsorted(cumsum, rolloff_threshold)
    features['spectral_rolloff'] = freqs[min(rolloff_idx, len(freqs) - 1)]
    
    # Spectral flatness (how noise-like vs tonal)
    geometric_mean = np.exp(np.mean(np.log(fft_norm + 1e-10)))
    arithmetic_mean = np.mean(fft_norm)
    features['spectral_flatness'] = geometric_mean / (arithmetic_mean + 1e-10)
    
    # Band energies (divide spectrum into bands)
    nyquist = sample_rate / 2
    bands = [
        ('band_0_10hz', 0, 10),
        ('band_10_30hz', 10, 30),
        ('band_30_60hz', 30, 60),
        ('band_60_120hz', 60, 120),
        ('band_120_250hz', 120, nyquist),
    ]
    
    for name, low, high in bands:
        mask = (freqs >= low) & (freqs < high)
        features[name] = np.sum(fft[mask] ** 2)
    
    # Top-K peaks
    peak_indices, _ = signal.find_peaks(fft, height=np.max(fft) * 0.1)
    if len(peak_indices) > 0:
        # Sort by magnitude
        sorted_peaks = sorted(peak_indices, key=lambda i: fft[i], reverse=True)
        
        # Get top 3 peaks
        for k in range(3):
            if k < len(sorted_peaks):
                features[f'peak_{k+1}_freq'] = freqs[sorted_peaks[k]]
                features[f'peak_{k+1}_mag'] = fft[sorted_peaks[k]]
            else:
                features[f'peak_{k+1}_freq'] = 0
                features[f'peak_{k+1}_mag'] = 0
    else:
        for k in range(3):
            features[f'peak_{k+1}_freq'] = 0
            features[f'peak_{k+1}_mag'] = 0
    
    # Dominant frequency
    features['dominant_freq'] = freqs[np.argmax(fft)]
    features['dominant_mag'] = np.max(fft)
    
    return features


def process_file(filepath: Path, state: str, sample_rate: int = SAMPLE_RATE) -> List[Dict]:
    """Process a single file and extract features for all windows."""
    timestamps, values = load_data_file(filepath)
    
    window_samples = int(WINDOW_SIZE_SEC * sample_rate)
    step_samples = int(window_samples * (1 - OVERLAP))
    
    features_list = []
    
    # Slide window
    for start in range(0, len(values) - window_samples + 1, step_samples):
        window = values[start:start + window_samples].astype(float)
        
        # Extract features
        time_feats = extract_time_features(window)
        freq_feats = extract_frequency_features(window, sample_rate)
        
        # Combine
        all_feats = {**time_feats, **freq_feats}
        all_feats['state'] = state
        all_feats['source_file'] = filepath.name
        all_feats['window_start'] = start
        all_feats['window_end'] = start + window_samples
        
        features_list.append(all_feats)
    
    return features_list


def main():
    parser = argparse.ArgumentParser(description='Extract features from magnetic fingerprint data')
    parser.add_argument('--input', '-i', type=str, default='../data',
                        help='Input data directory')
    parser.add_argument('--output', '-o', type=str, default='features.csv',
                        help='Output features file')
    parser.add_argument('--sample-rate', type=int, default=SAMPLE_RATE,
                        help=f'Sample rate in Hz (default: {SAMPLE_RATE})')
    parser.add_argument('--window', type=float, default=WINDOW_SIZE_SEC,
                        help=f'Window size in seconds (default: {WINDOW_SIZE_SEC})')
    
    args = parser.parse_args()
    
    input_dir = Path(args.input)
    if not input_dir.exists():
        print(f"Error: Input directory not found: {input_dir}")
        return
    
    # Find all state directories
    all_features = []
    
    for state_dir in input_dir.iterdir():
        if state_dir.is_dir():
            state = state_dir.name
            print(f"\nProcessing state: {state}")
            
            for csv_file in state_dir.glob("*.csv"):
                print(f"  - {csv_file.name}")
                features = process_file(csv_file, state, args.sample_rate)
                all_features.extend(features)
                print(f"    Extracted {len(features)} windows")
    
    if not all_features:
        print("\nNo data files found!")
        return
    
    # Create DataFrame and save
    df = pd.DataFrame(all_features)
    
    # Reorder columns (state and metadata first)
    meta_cols = ['state', 'source_file', 'window_start', 'window_end']
    feature_cols = [c for c in df.columns if c not in meta_cols]
    df = df[meta_cols + sorted(feature_cols)]
    
    output_path = Path(args.output)
    df.to_csv(output_path, index=False)
    
    print(f"\n{'='*50}")
    print(f"Feature extraction complete!")
    print(f"{'='*50}")
    print(f"Total windows: {len(df)}")
    print(f"States: {df['state'].value_counts().to_dict()}")
    print(f"Features: {len(feature_cols)}")
    print(f"Output: {output_path}")


if __name__ == '__main__':
    main()

