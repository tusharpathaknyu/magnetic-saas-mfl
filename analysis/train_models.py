#!/usr/bin/env python3
"""
Model Training Pipeline for Magnetic Fingerprints

Trains both classification and anomaly detection models.

Usage:
    python train_models.py --features features.csv
"""

import argparse
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.svm import OneClassSVM
from sklearn.metrics import (
    accuracy_score, classification_report, confusion_matrix,
    f1_score
)
import matplotlib.pyplot as plt
import seaborn as sns


def load_features(filepath: Path) -> pd.DataFrame:
    """Load features CSV."""
    return pd.read_csv(filepath)


def prepare_data(df: pd.DataFrame):
    """Prepare features and labels for training."""
    # Separate metadata and features
    meta_cols = ['state', 'source_file', 'window_start', 'window_end']
    feature_cols = [c for c in df.columns if c not in meta_cols]
    
    X = df[feature_cols].values
    y = df['state'].values
    
    return X, y, feature_cols


def train_classifier(X_train, y_train, X_test, y_test, model_type='rf'):
    """Train a classification model."""
    
    if model_type == 'rf':
        model = RandomForestClassifier(
            n_estimators=100,
            max_depth=10,
            random_state=42,
            n_jobs=-1
        )
    elif model_type == 'lr':
        model = LogisticRegression(
            max_iter=1000,
            random_state=42,
            n_jobs=-1
        )
    else:
        raise ValueError(f"Unknown model type: {model_type}")
    
    # Train
    model.fit(X_train, y_train)
    
    # Evaluate
    y_pred = model.predict(X_test)
    
    accuracy = accuracy_score(y_test, y_pred)
    f1 = f1_score(y_test, y_pred, average='weighted')
    
    return model, accuracy, f1, y_pred


def train_anomaly_detector(X_normal, detector_type='iforest'):
    """Train anomaly detection on normal data only."""
    
    if detector_type == 'iforest':
        model = IsolationForest(
            n_estimators=100,
            contamination=0.05,
            random_state=42,
            n_jobs=-1
        )
    elif detector_type == 'ocsvm':
        model = OneClassSVM(
            kernel='rbf',
            nu=0.05,
            gamma='auto'
        )
    else:
        raise ValueError(f"Unknown detector type: {detector_type}")
    
    model.fit(X_normal)
    return model


def plot_confusion_matrix(y_true, y_pred, labels, output_path: Path):
    """Plot and save confusion matrix."""
    cm = confusion_matrix(y_true, y_pred, labels=labels)
    
    plt.figure(figsize=(8, 6))
    sns.heatmap(
        cm, 
        annot=True, 
        fmt='d', 
        cmap='Blues',
        xticklabels=labels,
        yticklabels=labels
    )
    plt.xlabel('Predicted')
    plt.ylabel('Actual')
    plt.title('Confusion Matrix - Load State Classification')
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()
    print(f"Saved confusion matrix: {output_path}")


def plot_feature_importance(model, feature_names, output_path: Path, top_n=20):
    """Plot feature importance for tree-based models."""
    if not hasattr(model, 'feature_importances_'):
        return
    
    importances = model.feature_importances_
    indices = np.argsort(importances)[-top_n:]
    
    plt.figure(figsize=(10, 8))
    plt.barh(range(len(indices)), importances[indices])
    plt.yticks(range(len(indices)), [feature_names[i] for i in indices])
    plt.xlabel('Feature Importance')
    plt.title(f'Top {top_n} Most Important Features')
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()
    print(f"Saved feature importance: {output_path}")


def main():
    parser = argparse.ArgumentParser(description='Train models on magnetic fingerprint features')
    parser.add_argument('--features', '-f', type=str, default='features.csv',
                        help='Features CSV file')
    parser.add_argument('--output-dir', '-o', type=str, default='models',
                        help='Output directory for models')
    parser.add_argument('--normal-state', type=str, default='idle',
                        help='State to use as "normal" for anomaly detection')
    
    args = parser.parse_args()
    
    # Load data
    print(f"\nLoading features from: {args.features}")
    df = load_features(Path(args.features))
    print(f"Total samples: {len(df)}")
    print(f"States: {df['state'].value_counts().to_dict()}")
    
    # Prepare data
    X, y, feature_names = prepare_data(df)
    
    # Encode labels
    le = LabelEncoder()
    y_encoded = le.fit_transform(y)
    labels = le.classes_
    
    # Scale features
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(
        X_scaled, y_encoded, test_size=0.2, random_state=42, stratify=y_encoded
    )
    
    print(f"\nTrain samples: {len(X_train)}")
    print(f"Test samples: {len(X_test)}")
    
    # Create output directory
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # ========== Classification ==========
    print("\n" + "="*50)
    print("Training Classification Models")
    print("="*50)
    
    # Random Forest
    print("\n--- Random Forest ---")
    rf_model, rf_acc, rf_f1, rf_pred = train_classifier(
        X_train, y_train, X_test, y_test, model_type='rf'
    )
    print(f"Accuracy: {rf_acc:.4f}")
    print(f"Weighted F1: {rf_f1:.4f}")
    print("\nClassification Report:")
    print(classification_report(y_test, rf_pred, target_names=labels))
    
    # Logistic Regression
    print("\n--- Logistic Regression ---")
    lr_model, lr_acc, lr_f1, lr_pred = train_classifier(
        X_train, y_train, X_test, y_test, model_type='lr'
    )
    print(f"Accuracy: {lr_acc:.4f}")
    print(f"Weighted F1: {lr_f1:.4f}")
    
    # Cross-validation
    print("\n--- Cross-Validation (Random Forest) ---")
    cv_scores = cross_val_score(rf_model, X_scaled, y_encoded, cv=5)
    print(f"CV Accuracy: {cv_scores.mean():.4f} (+/- {cv_scores.std()*2:.4f})")
    
    # ========== Anomaly Detection ==========
    print("\n" + "="*50)
    print("Training Anomaly Detection Models")
    print("="*50)
    
    # Get "normal" data
    normal_mask = df['state'] == args.normal_state
    X_normal = X_scaled[normal_mask]
    print(f"\nUsing '{args.normal_state}' as normal state ({len(X_normal)} samples)")
    
    # Isolation Forest
    print("\n--- Isolation Forest ---")
    iforest = train_anomaly_detector(X_normal, detector_type='iforest')
    
    # Test on all data
    anomaly_scores = iforest.decision_function(X_scaled)
    anomaly_preds = iforest.predict(X_scaled)
    
    # Count anomalies per state
    print("\nAnomaly detection results:")
    for state in labels:
        state_mask = df['state'] == state
        n_anomalies = np.sum(anomaly_preds[state_mask] == -1)
        n_total = np.sum(state_mask)
        print(f"  {state}: {n_anomalies}/{n_total} detected as anomalies ({100*n_anomalies/n_total:.1f}%)")
    
    # ========== Save Models ==========
    print("\n" + "="*50)
    print("Saving Models")
    print("="*50)
    
    # Save classifier
    classifier_path = output_dir / 'classifier_rf.pkl'
    with open(classifier_path, 'wb') as f:
        pickle.dump({
            'model': rf_model,
            'scaler': scaler,
            'label_encoder': le,
            'feature_names': feature_names
        }, f)
    print(f"Saved classifier: {classifier_path}")
    
    # Save anomaly detector
    anomaly_path = output_dir / 'anomaly_iforest.pkl'
    with open(anomaly_path, 'wb') as f:
        pickle.dump({
            'model': iforest,
            'scaler': scaler,
            'normal_state': args.normal_state,
            'feature_names': feature_names
        }, f)
    print(f"Saved anomaly detector: {anomaly_path}")
    
    # ========== Visualizations ==========
    print("\n" + "="*50)
    print("Generating Visualizations")
    print("="*50)
    
    # Confusion matrix
    plot_confusion_matrix(
        le.inverse_transform(y_test),
        le.inverse_transform(rf_pred),
        labels,
        output_dir / 'confusion_matrix.png'
    )
    
    # Feature importance
    plot_feature_importance(
        rf_model,
        feature_names,
        output_dir / 'feature_importance.png'
    )
    
    print("\n" + "="*50)
    print("Training Complete!")
    print("="*50)
    print(f"\nBest classifier accuracy: {max(rf_acc, lr_acc):.4f}")
    print(f"Models saved to: {output_dir}")


if __name__ == '__main__':
    main()

