"""
Plot LLM classification validation metrics from the test-set predictions.

Confusion matrix, accuracy by industry, industry frequency (actual vs
predicted), and a combined panel used in the paper.

Inputs:  output/tables/classification/test_predictions.csv
Outputs: output/figures/explore/{confusion_matrix,accuracy_by_industry,
         industry_frequency,combined_validation_metrics}.{pdf,png}
Network: none.

Usage: .venv/bin/python code/explore/plot_classification_metrics.py
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import os
from sklearn.metrics import confusion_matrix, accuracy_score

import project

# Configuration
DATA_FILE = project.output("tables", "classification", "test_predictions.csv")
OUTPUT_DIR = project.output("figures", "explore")

os.makedirs(OUTPUT_DIR, exist_ok=True)

def load_data():
    """Load validation predictions."""
    if not os.path.exists(DATA_FILE):
        print(f"Data file not found: {DATA_FILE}")
        return None
    
    df = pd.read_csv(DATA_FILE)
    return df

def normalize_label(label):
    """Normalize industry label for comparison."""
    if pd.isna(label):
        return "Unknown"
    return label.strip()

def shorten_label(label):
    """Shorten long industry names for plotting."""
    mapping = {
        "Administrative and Support and Waste Management and Remediation Services": "Admin & Support",
        "Administrative and waste services": "Admin & Support",
        "Agriculture, Forestry, Fishing and Hunting": "Agriculture",
        "Agriculture, forestry, fishing, and hunting": "Agriculture",
        "Health Care and Social Assistance": "Health Care",
        "Health care and social assistance": "Health Care",
        "Transportation and Warehousing": "Transport & Warehousing",
        "Transportation and warehousing": "Transport & Warehousing",
        "Professional, Scientific, and Technical Services": "Prof. & Tech. Svcs",
        "Professional and technical services": "Prof. & Tech. Svcs",
        "Management of Companies and Enterprises": "Management",
        "Management of companies and enterprises": "Management",
        "Real Estate and Rental and Leasing": "Real Estate",
        "Real estate rental and leasing": "Real Estate",
        "Arts, Entertainment, and Recreation": "Arts & Recreation",
        "Arts, entertainment, and recreation": "Arts & Recreation",
        "Accommodation and Food Services": "Accommodation & Food",
        "Accommodation and food services": "Accommodation & Food",
        "Other Services (except Public Administration)": "Other Services",
        "Other services (excl public administration)": "Other Services",
        "Mining, Quarrying, and Oil and Gas Extraction": "Mining & Oil",
        "Mining": "Mining & Oil",
        "Retail Trade": "Retail",
        "Retail trade": "Retail",
        "Wholesale Trade": "Wholesale",
        "Wholesale trade": "Wholesale",
        "Finance and Insurance": "Finance",
        "Finance and insurance": "Finance",
        "Educational Services": "Education",
        "Educational services": "Education",
        "Public Administration (not covered in economic census)": "Public Admin",
        "Public administration": "Public Admin"
    }
    return mapping.get(label, label)

def plot_confusion_matrix(df):
    """Plot confusion matrix."""
    # Normalize labels
    df['actual_clean'] = df['actual_sector'].apply(normalize_label).apply(shorten_label)
    df['predicted_clean'] = df['predicted_sector'].apply(normalize_label).apply(shorten_label)
    
    # Get unique labels
    # Get unique labels sorted by frequency in actual data
    label_counts = df['actual_clean'].value_counts()
    labels = label_counts.index.tolist()
    
    # Ensure all predicted labels are also included (append any missing ones at the end)
    pred_labels = df['predicted_clean'].unique()
    for label in pred_labels:
        if label not in labels:
            labels.append(label)
    
    # Filter out "Unknown" if desired, but for confusion matrix it's good to see mistakes
    # If "Unknown" is not in actuals but is in predictions, it shows up.
    
    cm = confusion_matrix(df['actual_clean'], df['predicted_clean'], labels=labels)
    
    # Normalize by row (true class)
    # Handle division by zero if a class has no actual instances
    row_sums = cm.sum(axis=1)[:, np.newaxis]
    cm_norm = np.zeros_like(cm, dtype=float)
    np.divide(cm, row_sums, out=cm_norm, where=row_sums!=0)
    
    plt.figure(figsize=(14, 12))
    sns.heatmap(cm_norm, annot=False, fmt='.2f', cmap='Blues',
                xticklabels=labels, yticklabels=labels)
    
    plt.title("Confusion Matrix (Normalized by True Class)", fontsize=16, fontweight='bold')
    plt.xlabel("Predicted Industry", fontsize=12)
    plt.ylabel("Actual Industry", fontsize=12)
    plt.xticks(rotation=45, ha='right')
    plt.yticks(rotation=0)
    
    plt.tight_layout()
    output_path = os.path.join(OUTPUT_DIR, "confusion_matrix.pdf")
    plt.savefig(output_path)
    plt.savefig(output_path.replace(".pdf", ".png"), dpi=300)
    print(f"Saved {output_path} and PNG")
    plt.close()

def plot_accuracy_by_industry(df):
    """Plot accuracy per industry."""
    # Normalize labels
    df['actual_clean'] = df['actual_sector'].apply(normalize_label).apply(shorten_label)
    df['predicted_clean'] = df['predicted_sector'].apply(normalize_label).apply(shorten_label)
    
    # Calculate accuracy per industry
    accuracies = []
    industries = sorted(df['actual_clean'].unique())
    
    for ind in industries:
        subset = df[df['actual_clean'] == ind]
        if len(subset) > 0:
            acc = accuracy_score(subset['actual_clean'], subset['predicted_clean'])
            count = len(subset)
            accuracies.append({'Industry': ind, 'Accuracy': acc, 'Count': count})
            
    acc_df = pd.DataFrame(accuracies).sort_values('Accuracy', ascending=False)
    
    plt.figure(figsize=(12, 8))
    sns.barplot(x='Accuracy', y='Industry', data=acc_df, palette="viridis")
    
    plt.title("Classification Accuracy by Industry", fontsize=16, fontweight='bold')
    plt.xlabel("Accuracy", fontsize=12)
    plt.ylabel("Industry", fontsize=12)
    plt.xlim(0, 1.0)
    plt.grid(axis='x', alpha=0.3)
    
    # Add count labels
    for i, p in enumerate(plt.gca().patches):
        width = p.get_width()
        plt.text(width + 0.01, p.get_y() + p.get_height()/2, 
                 f"n={acc_df.iloc[i]['Count']}", 
                 va='center', fontsize=10)
    
    plt.tight_layout()
    output_path = os.path.join(OUTPUT_DIR, "accuracy_by_industry.pdf")
    plt.savefig(output_path)
    plt.savefig(output_path.replace(".pdf", ".png"), dpi=300)
    print(f"Saved {output_path} and PNG")
    print(f"Saved {output_path} and PNG")
    plt.close()

def plot_industry_frequency(df):
    """Plot frequency of each industry in validation data."""
    # Normalize labels
    df['actual_clean'] = df['actual_sector'].apply(normalize_label).apply(shorten_label)
    
    # Count frequencies
    counts = df['actual_clean'].value_counts()
    
    plt.figure(figsize=(10, 12)) # Taller to match confusion matrix height roughly
    sns.barplot(x=counts.values, y=counts.index, palette="viridis")
    
    plt.title("Industry Frequency in Validation Data", fontsize=16, fontweight='bold')
    plt.xlabel("Number of Notices", fontsize=12)
    plt.ylabel("Industry", fontsize=12)
    plt.grid(axis='x', alpha=0.3)
    
    # Add count labels
    for i, p in enumerate(plt.gca().patches):
        width = p.get_width()
        plt.text(width + 5, p.get_y() + p.get_height()/2, 
                 f"{int(width)}", 
                 va='center', fontsize=10)
    
    plt.tight_layout()
    output_path = os.path.join(OUTPUT_DIR, "industry_frequency.pdf")
    plt.savefig(output_path)
    plt.savefig(output_path.replace(".pdf", ".png"), dpi=300)
    print(f"Saved {output_path} and PNG")
    plt.close()

def plot_combined_metrics(df):
    """Plot confusion matrix and industry frequency side-by-side with shared Y-axis."""
    # Normalize labels
    df['actual_clean'] = df['actual_sector'].apply(normalize_label).apply(shorten_label)
    df['predicted_clean'] = df['predicted_sector'].apply(normalize_label).apply(shorten_label)
    
    # Get unique labels sorted by frequency in actual data
    label_counts = df['actual_clean'].value_counts()
    labels = label_counts.index.tolist()
    
    # Ensure all predicted labels are also included
    pred_labels = df['predicted_clean'].unique()
    for label in pred_labels:
        if label not in labels:
            labels.append(label)
            
    # --- Confusion Matrix Calculation ---
    cm = confusion_matrix(df['actual_clean'], df['predicted_clean'], labels=labels)
    
    # Normalize by row
    row_sums = cm.sum(axis=1)[:, np.newaxis]
    cm_norm = np.zeros_like(cm, dtype=float)
    np.divide(cm, row_sums, out=cm_norm, where=row_sums!=0)
    
    n_labels = len(labels)
    
    # --- Plotting ---
    fig, axes = plt.subplots(1, 2, figsize=(20, 12), 
                             gridspec_kw={'width_ratios': [1.5, 1]})
    
    # Adjust layout: more space at left for colorbar, less at bottom
    # Increased left from 0.15 to 0.18 to make room for colorbar AND axis label
    plt.subplots_adjust(left=0.18, right=0.95, top=0.90, bottom=0.22, wspace=0.05)
    
    # Main title
    fig.suptitle("Industry Classification Performance", fontsize=18, fontweight='bold', y=0.96)
    
    # Left Panel: Confusion Matrix
    # Added linewidths and linecolor to create thin lines between cells
    heatmap = sns.heatmap(cm_norm, annot=False, fmt='.2f', cmap='Blues',
                          xticklabels=labels, yticklabels=labels, ax=axes[0], cbar=False,
                          linewidths=0.5, linecolor='lightgray')
    
    # Remove manual horizontal lines since we now use linewidths
    # for i in range(1, n_labels):
    #     axes[0].axhline(y=i, color='white', linewidth=0.5, alpha=0.7)
    
    axes[0].set_title("Confusion Matrix (Row-Normalized)", fontsize=14, fontweight='bold', pad=10)
    axes[0].set_xlabel("Predicted Industry", fontsize=12, labelpad=10)
    axes[0].set_ylabel("Actual Industry", fontsize=12)
    
    # Fix x-axis tick labels - rotate and align properly
    axes[0].set_xticklabels(axes[0].get_xticklabels(), rotation=45, ha='right', rotation_mode='anchor')
    
    # Right Panel: Industry Frequency using horizontal bars aligned to heatmap cells
    counts = df['actual_clean'].value_counts()
    counts_aligned = counts.reindex(labels, fill_value=0)
    
    # Heatmap y-positions: cell centers are at 0.5, 1.5, 2.5, ... (n-0.5)
    y_positions = np.arange(n_labels) + 0.5
    bar_height = 0.8  # Slightly less than 1 to leave gaps between bars
    
    # Use barh for precise positioning
    bars = axes[1].barh(y_positions, counts_aligned.values, height=bar_height, 
                        color=sns.color_palette("viridis", n_labels))
    
    # Match the y-axis limits and direction to the heatmap
    axes[1].set_ylim(n_labels, 0)  # Inverted to match heatmap (top to bottom)
    axes[1].set_yticks([])  # Hide y-ticks since heatmap shows labels
    
    axes[1].set_title("Sample Distribution", fontsize=14, fontweight='bold', pad=10)
    axes[1].set_xlabel("Number of Notices", fontsize=12)
    axes[1].set_ylabel("")
    axes[1].grid(axis='x', alpha=0.3)
    
    # Add count labels
    for i, (bar, count) in enumerate(zip(bars, counts_aligned.values)):
        if count > 0:
            axes[1].text(count + 5, y_positions[i], 
                     f"{int(count)}", 
                     va='center', fontsize=10)
    
    # Add colorbar to the LEFT of the confusion matrix
    # Position it in the left margin
    heatmap_pos = axes[0].get_position()
    # x, y, width, height
    # Moved x to 0.04 to give space for the axis label which is around 0.10-0.12
    cbar_ax = fig.add_axes([0.04, heatmap_pos.y0, 0.02, heatmap_pos.height])
    
    # Create a ScalarMappable for the colorbar
    sm = plt.cm.ScalarMappable(cmap='Blues', norm=plt.Normalize(vmin=0, vmax=1))
    sm.set_array([])
    # Vertical orientation
    cbar = fig.colorbar(sm, cax=cbar_ax, orientation='vertical')
    # Label on the left side of the bar
    cbar.ax.yaxis.set_ticks_position('left')
    cbar.ax.yaxis.set_label_position('left')
    cbar.set_label('Classification Rate', fontsize=12, labelpad=5)
    
    # Add box around colorbar (legend)
    cbar.outline.set_visible(True)
    cbar.outline.set_linewidth(1)
    cbar.outline.set_edgecolor('black')
    
    output_path = os.path.join(OUTPUT_DIR, "combined_validation_metrics.pdf")
    plt.savefig(output_path)
    plt.savefig(output_path.replace(".pdf", ".png"), dpi=300)
    print(f"Saved {output_path} and PNG")
    plt.close()

def main():
    print("Loading validation data...")
    df = load_data()
    if df is not None:
        print("Plotting Confusion Matrix...")
        plot_confusion_matrix(df)
        
        print("Plotting Accuracy by Industry...")
        plot_accuracy_by_industry(df)

        print("Plotting Industry Frequency...")
        plot_industry_frequency(df)

        print("Plotting Combined Metrics...")
        plot_combined_metrics(df)

if __name__ == '__main__':
    main()