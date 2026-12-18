import numpy as np
import matplotlib.pyplot as plt

def fractal_dimension_1d(y, max_box_size=None, save_path="fractal_dimension_1d.png"):
    """
    Estimates the Minkowski–Bouligand (box-counting) fractal dimension of a 1D time series,
    plots the original signal alongside the log-log fit, and saves the plot image.
    """
    n = len(y)
    if max_box_size is None:
        max_box_size = n // 4
        
    # Normalize y to scale proportionally with x domain length n
    y_norm = (y - np.min(y)) / (np.max(y) - np.min(y)) * n
    
    # Range of box sizes (powers of 2)
    box_sizes = np.power(2, np.arange(1, int(np.log2(max_box_size))))
    counts = []

    for scale in box_sizes:
        num_boxes = 0
        for i in range(0, n, scale):
            segment = y_norm[i : i + scale]
            if len(segment) > 0:
                height_range = np.max(segment) - np.min(segment)
                boxes_needed = np.ceil(height_range / scale) + 1
                num_boxes += boxes_needed
        counts.append(num_boxes)

    # Log values
    log_inv_sizes = np.log(1.0 / box_sizes)
    log_counts = np.log(counts)

    # Linear regression fit: log(N) = D * log(1/s) + C
    coeffs = np.polyfit(log_inv_sizes, log_counts, 1)
    fractal_dim, intercept = coeffs[0], coeffs[1]

    # --- Plotting & Saving ---
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))

    # Panel 1: Original 1D Signal
    axes[0].plot(y, color='crimson', linewidth=1.2, label='1D Signal')
    axes[0].set_title("Input Time Series / Signal")
    axes[0].set_xlabel("Index")
    axes[0].set_ylabel("Value")
    axes[0].grid(True, linestyle='--', alpha=0.6)
    axes[0].legend()

    # Panel 2: Log-Log Box-Counting Fit
    axes[1].scatter(log_inv_sizes, log_counts, color='crimson', label='Box Count Data', zorder=3)
    axes[1].plot(log_inv_sizes, fractal_dim * log_inv_sizes + intercept, color='navy', linestyle='--',
                 label=f'Fit Line (Slope D = {fractal_dim:.4f})')
    axes[1].set_xlabel(r"$\ln(1 / s)$")
    axes[1].set_ylabel(r"$\ln(N(s))$")
    axes[1].set_title("Box-Counting Log-Log Plot")
    axes[1].grid(True, linestyle='--', alpha=0.6)
    axes[1].legend()

    plt.tight_layout()

    # Save figure if path provided
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        print(f"Plot saved to: {save_path}")

    plt.show()

    return fractal_dim

# Example usage:
y_data = np.random.normal(0, 1, 1000).cumsum()  # Brownian motion example
D = fractal_dimension_1d(y_data, save_path="fractal_1d_result.png")
print(f"Fractal Dimension: {D:.4f}")