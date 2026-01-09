#!/usr/bin/env python3
"""
Magnetic Fingerprint Dashboard - Real-time Monitoring

A Streamlit-based dashboard for live visualization and anomaly detection.

Usage:
    streamlit run app.py
"""

import time
import pickle
from pathlib import Path
from collections import deque
from threading import Thread, Event

import streamlit as st
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import serial
import serial.tools.list_ports

# ============== PAGE CONFIG ==============
st.set_page_config(
    page_title="Magnetic Fingerprint Monitor",
    page_icon="🧲",
    layout="wide"
)

# ============== CONSTANTS ==============
SAMPLE_RATE = 500
BUFFER_SIZE = 5000  # 10 seconds at 500 Hz
FEATURE_WINDOW = 500  # 1 second


def find_serial_ports():
    """Find available serial ports."""
    ports = serial.tools.list_ports.comports()
    return [p.device for p in ports]


def extract_features_from_window(window: np.ndarray) -> dict:
    """Extract features from a single window for prediction."""
    from scipy import stats, signal
    
    features = {}
    
    # Time domain
    features['mean'] = np.mean(window)
    features['std'] = np.std(window)
    features['rms'] = np.sqrt(np.mean(window ** 2))
    features['peak_to_peak'] = np.max(window) - np.min(window)
    features['skewness'] = stats.skew(window)
    features['kurtosis'] = stats.kurtosis(window)
    
    if features['rms'] > 0:
        features['crest_factor'] = np.max(np.abs(window)) / features['rms']
    else:
        features['crest_factor'] = 0
    
    # Frequency domain
    centered = window - np.mean(window)
    fft = np.abs(np.fft.rfft(centered))
    freqs = np.fft.rfftfreq(len(centered), 1.0 / SAMPLE_RATE)
    
    features['spectral_energy'] = np.sum(fft ** 2)
    if np.sum(fft) > 0:
        features['spectral_centroid'] = np.sum(freqs * fft) / np.sum(fft)
    else:
        features['spectral_centroid'] = 0
    
    features['dominant_freq'] = freqs[np.argmax(fft)]
    
    return features


def load_models():
    """Load trained models."""
    models = {}
    model_dir = Path(__file__).parent.parent / 'analysis' / 'models'
    
    classifier_path = model_dir / 'classifier_rf.pkl'
    if classifier_path.exists():
        with open(classifier_path, 'rb') as f:
            models['classifier'] = pickle.load(f)
    
    anomaly_path = model_dir / 'anomaly_iforest.pkl'
    if anomaly_path.exists():
        with open(anomaly_path, 'rb') as f:
            models['anomaly'] = pickle.load(f)
    
    return models


def main():
    st.title("🧲 Magnetic Fingerprint Monitor")
    st.markdown("Real-time Hall sensor visualization and anomaly detection")
    
    # Sidebar configuration
    st.sidebar.header("⚙️ Configuration")
    
    ports = find_serial_ports()
    if not ports:
        st.error("No serial ports found. Connect your ESP32.")
        return
    
    selected_port = st.sidebar.selectbox("Serial Port", ports)
    baud_rate = st.sidebar.selectbox("Baud Rate", [115200, 9600, 57600], index=0)
    
    # Load models
    models = load_models()
    has_classifier = 'classifier' in models
    has_anomaly = 'anomaly' in models
    
    st.sidebar.markdown("---")
    st.sidebar.header("📊 Models")
    st.sidebar.write(f"Classifier: {'✅' if has_classifier else '❌ Not found'}")
    st.sidebar.write(f"Anomaly Detector: {'✅' if has_anomaly else '❌ Not found'}")
    
    # Control buttons
    col1, col2, col3 = st.columns(3)
    
    if 'running' not in st.session_state:
        st.session_state.running = False
        st.session_state.data_buffer = deque(maxlen=BUFFER_SIZE)
        st.session_state.baseline = None
    
    with col1:
        if st.button("▶️ Start" if not st.session_state.running else "⏹️ Stop", 
                     type="primary"):
            st.session_state.running = not st.session_state.running
    
    with col2:
        if st.button("🔄 Calibrate Baseline"):
            if len(st.session_state.data_buffer) >= FEATURE_WINDOW:
                st.session_state.baseline = np.array(list(st.session_state.data_buffer)[-FEATURE_WINDOW:])
                st.success("Baseline calibrated!")
    
    with col3:
        if st.button("🗑️ Clear Data"):
            st.session_state.data_buffer.clear()
            st.session_state.baseline = None
    
    # Main display area
    chart_placeholder = st.empty()
    metrics_placeholder = st.empty()
    
    # Status
    status_col1, status_col2, status_col3, status_col4 = st.columns(4)
    
    if st.session_state.running:
        try:
            ser = serial.Serial(selected_port, baud_rate, timeout=0.1)
            ser.write(b"START\n")
            time.sleep(0.5)
            
            st.info(f"Connected to {selected_port}")
            
            while st.session_state.running:
                # Read data
                if ser.in_waiting:
                    line = ser.readline().decode('utf-8', errors='ignore').strip()
                    if line and not line.startswith('#'):
                        parts = line.split(',')
                        if len(parts) >= 2:
                            try:
                                val = int(parts[1])
                                st.session_state.data_buffer.append(val)
                            except ValueError:
                                pass
                
                # Update display every 100ms
                data = np.array(list(st.session_state.data_buffer))
                
                if len(data) > 0:
                    # Create plot
                    fig = make_subplots(
                        rows=2, cols=1,
                        subplot_titles=('Raw Signal', 'Rolling Statistics'),
                        vertical_spacing=0.12
                    )
                    
                    # Raw signal
                    fig.add_trace(
                        go.Scatter(y=data[-2000:], mode='lines', name='ADC Value',
                                   line=dict(color='#1f77b4', width=1)),
                        row=1, col=1
                    )
                    
                    # Rolling mean
                    if len(data) > 100:
                        rolling_mean = pd.Series(data).rolling(100).mean().values
                        fig.add_trace(
                            go.Scatter(y=rolling_mean[-2000:], mode='lines', 
                                       name='Rolling Mean',
                                       line=dict(color='#ff7f0e', width=2)),
                            row=2, col=1
                        )
                    
                    fig.update_layout(
                        height=500,
                        showlegend=True,
                        margin=dict(l=50, r=50, t=50, b=50)
                    )
                    
                    chart_placeholder.plotly_chart(fig, use_container_width=True)
                    
                    # Metrics
                    with metrics_placeholder.container():
                        m1, m2, m3, m4 = st.columns(4)
                        
                        m1.metric("Samples", len(data))
                        m2.metric("Mean", f"{np.mean(data[-500:]):.1f}")
                        m3.metric("Std Dev", f"{np.std(data[-500:]):.1f}")
                        m4.metric("Range", f"{np.max(data[-500:]) - np.min(data[-500:]):.0f}")
                        
                        # Predictions
                        if len(data) >= FEATURE_WINDOW and (has_classifier or has_anomaly):
                            window = data[-FEATURE_WINDOW:].astype(float)
                            features = extract_features_from_window(window)
                            
                            p1, p2 = st.columns(2)
                            
                            if has_classifier:
                                clf_data = models['classifier']
                                scaler = clf_data['scaler']
                                model = clf_data['model']
                                le = clf_data['label_encoder']
                                feat_names = clf_data['feature_names']
                                
                                # Build feature vector (simplified)
                                X = np.zeros((1, len(feat_names)))
                                for i, name in enumerate(feat_names):
                                    if name in features:
                                        X[0, i] = features[name]
                                
                                X_scaled = scaler.transform(X)
                                pred = model.predict(X_scaled)[0]
                                state = le.inverse_transform([pred])[0]
                                
                                p1.metric("Predicted State", state.upper())
                            
                            if has_anomaly:
                                anom_data = models['anomaly']
                                anom_model = anom_data['model']
                                anom_scaler = anom_data['scaler']
                                feat_names = anom_data['feature_names']
                                
                                X = np.zeros((1, len(feat_names)))
                                for i, name in enumerate(feat_names):
                                    if name in features:
                                        X[0, i] = features[name]
                                
                                X_scaled = anom_scaler.transform(X)
                                score = anom_model.decision_function(X_scaled)[0]
                                is_anomaly = anom_model.predict(X_scaled)[0] == -1
                                
                                p2.metric(
                                    "Anomaly Score", 
                                    f"{score:.3f}",
                                    delta="ANOMALY" if is_anomaly else "Normal",
                                    delta_color="inverse" if is_anomaly else "off"
                                )
                
                time.sleep(0.1)
                st.rerun()
                
        except Exception as e:
            st.error(f"Error: {e}")
        finally:
            if 'ser' in locals():
                ser.write(b"STOP\n")
                ser.close()
    else:
        # Show static plot of buffered data
        data = np.array(list(st.session_state.data_buffer))
        if len(data) > 0:
            fig = go.Figure()
            fig.add_trace(go.Scatter(y=data, mode='lines', name='ADC Value'))
            fig.update_layout(
                title="Buffered Data (Streaming Stopped)",
                height=400
            )
            chart_placeholder.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Click 'Start' to begin streaming from the Hall sensor.")


if __name__ == '__main__':
    main()

