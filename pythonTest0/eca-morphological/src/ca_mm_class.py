"""ECA_MM class for multi-modal morphological operations."""

import cv2 as cv
import numpy as np

from ca_class import Eca

# Apply periodic (wrap) boundary condition to the morphological operations.
# OpenCV morphology does not support BORDER_WRAP, so when True the image is
# padded with fix_boundary_condition before the cv2 operation and cropped after.
FIX_BOUNDRY_CON = True


def boundary_pad(kernel, morph_op, iterations=1):
    """Compute the horizontal padding needed so the wrap border covers the
    full reach of the kernel over all iterations.

    Args:
        kernel (np.ndarray): Structuring element.
        morph_op (int): OpenCV morphology operation (cv.MORPH_*).
        iterations (int): Number of iterations.

    Returns:
        int: Number of columns to pad on each side.

    """
    kernel_width = kernel.shape[1]
    # Max distance from the (default, centered) anchor to the kernel edge.
    reach = max(kernel_width // 2, kernel_width - 1 - kernel_width // 2)
    # Compound operations (open, close, gradient, top/black hat) run
    # an erosion and a dilation, so the reach doubles.
    passes = 1 if morph_op in (cv.MORPH_DILATE, cv.MORPH_ERODE) else 2
    return reach * iterations * passes


def fix_boundary_condition(img, morph_op, kernel, iterations=1, border_type=cv.BORDER_WRAP):
    """Apply a morphological operation with a periodic boundary condition.

    The ECA evolution is periodic in space (columns), but not in time (rows).
    The image is padded left/right with border_type (wrap by default),
    the cv2 operation is applied and the result is cropped back to the
    original size. Rows keep the OpenCV default border.

    Args:
        img (np.ndarray): Grayscale image of the evolution (rows = time).
        morph_op (int): OpenCV morphology operation (cv.MORPH_*).
        kernel (np.ndarray): Structuring element.
        iterations (int): Number of iterations.
        border_type (int): OpenCV border type used for the padding.

    Returns:
        np.ndarray: Result of the operation with the same shape as img.

    """
    pad = boundary_pad(kernel, morph_op, iterations)
    padded = cv.copyMakeBorder(img, 0, 0, pad, pad, border_type)
    result = cv.morphologyEx(padded, morph_op, kernel, iterations=iterations)
    return result[:, pad : pad + img.shape[1]]


def apply_morphology(img, morph_op, kernel, iterations=1, fix_boundary=None):
    """Apply a morphological operation, with the periodic boundary fix when
    fix_boundary is True (defaults to FIX_BOUNDRY_CON). Used by EcaMm and the web app.
    """
    if fix_boundary is None:
        fix_boundary = FIX_BOUNDRY_CON
    if fix_boundary:
        return fix_boundary_condition(img, morph_op, kernel, iterations)
    return cv.morphologyEx(img, morph_op, kernel, iterations=iterations)


def invert_binarize(img, threshold=127):
    """The "none" operation: no morphology, only binarize the grayscale image
    (pixels > threshold are white) and swap 0 and 1 (black <-> white).
    Returns a uint8 image with values 0/255, like the other operations.
    """
    binary = np.where(img > threshold, 255, 0).astype(np.uint8)
    return 255 - binary


class EcaMm(Eca):
    """ECA_MM extends ECA to provide morphological operations
    dilation, erosion, gradient, black hat)
    on the cellular automaton evolution images using OpenCV.
    """

    def __init__(
        self,
        rule_number=22,
        kernel=np.array([[0, 1, 0], [1, 1, 1]], np.uint8),
        iterations=1,
    ):
        """Initialize the ECA_MM class.

        Args:
            rule_number (int): The rule number for the elementary cellular automaton.
            kernel (np.ndarray): The structuring element used for morphological operations.
            iterations (int): The number of iterations for morphological operations.

        """
        super().__init__(rule_number=rule_number)
        self.cell_color_1 = 1
        self.kernel = kernel
        self.image_file = ""
        self.iterations = iterations
        self.dilated_history = None
        self.eroded_history = None
        self.gradated_history = None
        self.black_hat_history = None


    def set_kernel(self, kernel):
        """Set the structuring element for morphological operations.

        Args:
            kernel (np.ndarray): The structuring element used for morphological operations.

        """
        self.kernel = kernel

    def set_iterations(self, iterations):
        """Set the number of iterations for morphological operations.

        Args:
            iterations (int): The number of iterations for morphological operations.

        """
        self.iterations = iterations

    def _boundary_pad(self, morph_op):
        """Columns to pad on each side for the wrap border (see boundary_pad)."""
        return boundary_pad(self.kernel, morph_op, self.iterations)

    def fix_boundary_condition(self, img, morph_op, border_type=cv.BORDER_WRAP):
        """Apply a morphological operation with a periodic boundary condition
        (see the module-level fix_boundary_condition)."""
        return fix_boundary_condition(img, morph_op, self.kernel, self.iterations, border_type)

    def _morphology(self, img, morph_op):
        """Apply a morphological operation, fixing the boundary if FIX_BOUNDRY_CON."""
        return apply_morphology(img, morph_op, self.kernel, self.iterations)

    def dilation(self):
        """Apply morphological dilation to the image."""
        dilated_filename = "dilated_image.png"
        if self.image_file == "":
            self.image_file = super()._print_img()
        img = cv.imread(self.image_file, 0)
        dilation = self._morphology(img, cv.MORPH_DILATE)
        self.dilated_history = (dilation > 0).astype(np.uint8)
        cv.imwrite(dilated_filename, dilation, [cv.IMWRITE_PNG_BILEVEL, 1])
        return dilated_filename

    def erosion(self):
        """Apply morphological erosion to the image."""
        eroded_filename = "eroded_image.png"
        if self.image_file == "":
            self.image_file = super()._print_img()
        img = cv.imread(self.image_file, 0)
        erosion = self._morphology(img, cv.MORPH_OPEN)
        self.eroded_history = (erosion > 0).astype(np.uint8)
        cv.imwrite(eroded_filename, erosion, [cv.IMWRITE_PNG_BILEVEL, 1])
        return eroded_filename

    def gradation(self):
        """Apply morphological gradient to the image."""
        gradient_filename = "gradient_image.png"
        if self.image_file == "":
            self.image_file = super()._print_img()
        img = cv.imread(self.image_file, 0)
        gradient = self._morphology(img, cv.MORPH_GRADIENT)
        self.gradated_history = (np.array(gradient) > 0).astype(np.uint8)
        cv.imwrite(gradient_filename, gradient, [cv.IMWRITE_PNG_BILEVEL, 1])
        return gradient_filename

    def black_hat(self):
        """Apply morphological black hat to the image."""
        black_hat_filename = "black_hat_image.png"
        if self.image_file == "":
            self.image_file = super()._print_img()
        img = cv.imread(self.image_file, 0)
        black_hat = self._morphology(img, cv.MORPH_BLACKHAT)
        self.black_hat_history = (black_hat > 0).astype(np.uint8)
        cv.imwrite(black_hat_filename, black_hat, [cv.IMWRITE_PNG_BILEVEL, 1])
        return black_hat_filename
 