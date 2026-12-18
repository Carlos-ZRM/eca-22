"""Example script for creating an ECA_MM object and applying all morphological operations."""

import string

import ca_mm_class
import numpy as np

kernel_custom = np.array(
    [[0, 0, 0, 1, 0, 0, 0], [0, 0, 1, 1, 1, 0, 0], [0, 1, 0, 0, 0, 1, 0], [1, 1, 1, 0, 1, 1, 1]],
    np.uint8,
)
kernel_custom = np.array([[0, 1, 0], [1, 1, 1]], np.uint8)
eca = ca_mm_class.EcaMm(rule_number=18)

#eca.define_evolution_config(size=2048, evolutions=1024, print_method="png_file", init_method="single_cell", )
eca.define_evolution_config(size=1000, evolutions=600, print_method="png_file", init_method="random", )
#eca.define_evolution_config(size=1000, evolutions=600, print_method="png_file", init_method="seed", seed="11111" )

with open("./init_state_rule18_300cells_62ce158411bd.bin", "rb") as _f:
    _bin = _f.read()
eca.set_init_state(_bin, expected_size=300)

eca.set_kernel(kernel_custom)
eca.set_iterations(2)
eca.set_pixel_size(1)
eca.rdensity = .02

# 1. Run Cellular Automata Evolution
eca.evolution()

# 2. Print & Save Base Histogram
eca.print_history()
eca.print_histogram(eca.history, save_file=True)

# 3. Apply Morphological Operations and store the resulting 2D NumPy arrays
eca.dilation()
dilated_matrix = eca.dilated_history
eca.erosion()
eroded_matrix = eca.eroded_history
eca.gradation()
gradated_matrix = eca.gradated_history
eca.black_hat()
black_hat_matrix = eca.black_hat_history

eca.print_history()

# 4. Generate & Save Histogram for Dilated Matrix (Passing the 2D Array!)
eca.print_histogram(
    dilated_matrix,
    finding_value=1, 
    save_file=True, 
    filename="dilated_histogram_rule_22.png",
    title="ECA-MM Dilation — Row-wise Frequency of 1 (Rule 22)"
)