"""ECA class for elementary cellular automata."""

import hashlib
import json
import time

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
import logging

from config import log_level

logging.basicConfig(level=logging.INFO, format='%(name)s - %(levelname)s - %(message)s')


class Eca:
    logging.basicConfig(level=logging.INFO, format='%(name)s - %(funcName)s - %(levelname)s - %(message)s')

    """ECA class for elementary cellular automata."""
    _FUNCTION_LOG_LEVELS = {
            '__init__':          logging.INFO,
    }
    dict_rules = {
        18: lambda P, Q, R: (~Q) & (P ^ R),
        22: lambda P, Q, R: (P ^ Q ^ R) ^ (P & Q & R),
        26: lambda P, Q, R: P ^ (R | (P & Q)),
        30: lambda P, Q, R: P ^ (Q | R),
        54: lambda P, Q, R:  Q ^ (P | R),
        60: lambda P, Q, R: P ^ Q,
        90: lambda P, Q, R: P ^ R,
        94: lambda P, Q, R: (Q & ~P) | (P ^ R),
        105: lambda P, Q, R: ~(P ^ Q ^ R),
        110: lambda P, Q, R: (Q & ~P) | (Q ^ R),
        106: lambda P, Q, R: R ^ (P & Q),
        122: lambda P, Q, R: (P & ~Q) | (Q ^ R),
        133: lambda P, Q, R: (~(P ^ R)) & (Q | (~P)),
        126: lambda P, Q, R: (P ^ Q) | (P ^ R),
        146: lambda P, Q, R: (P | Q) & (P ^ Q ^ R),
        150: lambda P, Q, R: P ^ Q ^ R,
        154: lambda P, Q, R: R ^ (P & ~Q),
        164: lambda P, Q, R: P ^ R ^ (P | Q | R),
        195: lambda P, Q, R: ~(P ^ Q),
        # Add more rules as needed, e.g.:
        # 90: lambda P, Q, R: A ^ C,
    }

    @property
    def rdensity(self):
        return self._rdensity

    @rdensity.setter
    def rdensity(self, value):
        if not (0.0 <= value <= 1.0):
            raise ValueError("rdensity must be between 0.0 and 1.0")
        self._rdensity = value
        
        if self.size is not None and self.init_method == "random":
            self.logger.debug(f"Re-initializing state with rdensity {self._rdensity}")
            self.init_state = self.init_random()

    def set_pixel_size(self, pixel_size):
        self.pixel_size = pixel_size

    def get_pixel_size(self):
        return self.pixel_size

    def get_init_state(self, as_binary=False):
        if as_binary:
            # Converts integer values to their binary bit representations
            return np.unpackbits(self.init_state.astype(np.uint8))
        return self.init_state

    def set_init_state(self, binary_content: bytes, expected_size: int | None = None) -> np.ndarray:
        """Load an initial state from raw binary content produced by /get_init_state.

        The binary_content must start with a 4-byte little-endian uint32 encoding the
        original cell count; the remaining bytes are the packed bits (np.packbits output).
        Unpacks the bits, trims padding, validates, and stores in self.init_state.

        Args:
            binary_content (bytes): Raw bytes — 4-byte header + packed bit data.
            expected_size  (int | None): If given, asserts unpacked length equals cell_space.
        Returns:
            np.ndarray: uint8 array of 0s and 1s stored as self.init_state.
        Raises:
            ValueError: If content is too short, malformed, or cell count mismatches.
        """
        if len(binary_content) < 4:
            raise ValueError("Binary content too short — expected at least a 4-byte cell-count header.")

        cell_count = int.from_bytes(binary_content[:4], byteorder="little")
        packed_bytes = binary_content[4:]

        if cell_count == 0:
            raise ValueError("Cell count encoded in the file header is 0 — file may be corrupted.")

        required_bytes = (cell_count + 7) // 8
        if len(packed_bytes) < required_bytes:
            raise ValueError(
                f"Packed data too short: need {required_bytes} bytes for {cell_count} cells, "
                f"got {len(packed_bytes)}."
            )

        unpacked = np.unpackbits(np.frombuffer(packed_bytes, dtype=np.uint8))
        state = unpacked[:cell_count].astype(np.uint8)

        unique = set(state.tolist())
        if not unique.issubset({0, 1}):
            raise ValueError(f"Decoded state contains unexpected values: {unique - {0, 1}}")

        if expected_size is not None and len(state) != expected_size:
            raise ValueError(
                f"Cell count in file ({len(state)}) does not match expected cell_space ({expected_size}). "
                "Load a compatible file or adjust cell space."
            )

        self.init_state = state
        self.logger.debug("set_init_state: loaded %d cells from binary content.", cell_count)
        self.logger.debug("set_init_state: init_state loaded — %d cells, ones=%d, zeros=%d, first10=%s",
                         cell_count, int(state.sum()), int((state == 0).sum()), state[:10].tolist())
        return self.init_state

    def init_state_to_bytes(self) -> bytes:
        """Serialize self.init_state to the binary seed format read by set_init_state.

        Layout: 4-byte little-endian uint32 cell count, then np.packbits of the cells
        (8 cells per byte, MSB first, last byte zero-padded).

        Returns:
            bytes: header + packed bit data.
        Raises:
            ValueError: If there is no init_state or it holds values other than 0/1.
        """
        if self.init_state is None:
            raise ValueError("No init_state to save. Initialize or run the CA first.")

        state = np.asarray(self.init_state).astype(np.uint8).ravel()
        unique = set(np.unique(state).tolist())
        if not unique.issubset({0, 1}):
            raise ValueError(f"init_state contains unexpected values: {unique - {0, 1}}")

        header = len(state).to_bytes(4, byteorder="little")
        return header + np.packbits(state).tobytes()

    def init_state_hash(self, length: int = 12) -> str:
        """Short content hash of the seed: sha256 of init_state_to_bytes(), first `length` hex chars.

        The same init_state always gives the same hash, so it identifies a seed
        independently of rule or number of generations.
        """
        return hashlib.sha256(self.init_state_to_bytes()).hexdigest()[:length]

    def save_init_state(self, path: str | None = None) -> str:
        """Save the initial state (seed) plus the config (rule, size, evolutions, ...)
        as a .bin file. Same layout as save(); loadable by Eca.from_file, set_init_state
        and the web app's "From file" input.

        Args:
            path (str | None): Output file path. Defaults to
                "init_state_rule{rule}_{cells}cells_{hash}.bin" in the current directory.
        Returns:
            str: The path written.
        """
        payload = self.to_bytes()   # seed + config trailer (rule, size, evolutions, ...)
        if path is None:
            path = (f"init_state_rule{self.rule_number}_{len(self.init_state)}cells_"
                    f"{self.init_state_hash()}.bin")
        with open(path, "wb") as f:
            f.write(payload)
        self.logger.info("save_init_state: wrote %d cells (%d bytes) to %s",
                         len(self.init_state), len(payload), path)
        return path

    def load_init_state(self, path: str, expected_size: int | None = None) -> np.ndarray:
        """Load an initial state (seed) from a .bin file written by save_init_state."""
        with open(path, "rb") as f:
            return self.set_init_state(f.read(), expected_size=expected_size)

    # --- Full object file: seed payload + JSON config trailer --------------------
    # Layout: [4B LE cell count][packed bits][JSON utf-8][4B LE JSON length][b"ECAMETA1"]
    # The first two parts are exactly the seed .bin format, and set_init_state ignores
    # trailing bytes, so the web app's "From file" input can still read these files.
    _META_MAGIC = b"ECAMETA1"
    _META_FIELDS = ("rule_number", "size", "evolutions", "init_method", "print_method",
                    "seed", "rdensity", "pixel_size", "cell_color_1")

    def get_config(self) -> dict:
        """Return the evolution config (everything needed to rebuild this Eca) as a dict."""
        config = {}
        for name in self._META_FIELDS:
            value = getattr(self, name, None)
            if isinstance(value, np.generic):
                value = value.item()
            config[name] = value
        return config

    def to_bytes(self) -> bytes:
        """Serialize seed + config: [seed .bin bytes][JSON config][4B LE JSON length][magic].

        The config always holds rule_number, size (cell count of init_state), evolutions,
        init_method, print_method, seed, rdensity, pixel_size, cell_color_1 and the seed hash.
        """
        payload = self.init_state_to_bytes()
        meta = self.get_config()
        meta["size"] = len(self.init_state)   # always the real cell count of the seed
        meta["init_state_hash"] = self.init_state_hash()
        meta["format_version"] = 1
        meta_bytes = json.dumps(meta).encode("utf-8")
        return (payload + meta_bytes + len(meta_bytes).to_bytes(4, byteorder="little")
                + self._META_MAGIC)

    def save(self, path: str | None = None) -> str:
        """Save this Eca (config + init_state) to one binary file. Rebuild it with Eca.from_file.

        Args:
            path (str | None): Output file path. Defaults to
                "eca_rule{rule}_{cells}cells_{hash}.bin" in the current directory.
        Returns:
            str: The path written.
        """
        seed_hash = self.init_state_hash()
        if path is None:
            path = f"eca_rule{self.rule_number}_{len(self.init_state)}cells_{seed_hash}.bin"
        with open(path, "wb") as f:
            f.write(self.to_bytes())
        self.logger.info("save: wrote Eca rule %s, %d cells, hash %s to %s",
                         self.rule_number, len(self.init_state), seed_hash, path)
        return path

    @classmethod
    def read_file(cls, path: str) -> tuple[bytes, dict | None]:
        """Read a .bin file and split it into (seed payload, config dict or None).

        A plain seed file (no config trailer) returns None as config.
        """
        with open(path, "rb") as f:
            return cls.split_bytes(f.read())

    @classmethod
    def split_bytes(cls, content: bytes) -> tuple[bytes, dict | None]:
        """Split raw file bytes into (seed payload, config dict or None)."""
        magic = cls._META_MAGIC
        if len(content) >= 4 + 4 + len(magic) and content.endswith(magic):
            meta_len = int.from_bytes(content[-len(magic) - 4:-len(magic)], byteorder="little")
            meta_end = len(content) - len(magic) - 4
            meta_start = meta_end - meta_len
            if meta_start >= 4:
                meta = json.loads(content[meta_start:meta_end].decode("utf-8"))
                return content[:meta_start], meta
        return content, None

    @classmethod
    def from_file(cls, path: str, rule_number: int | None = None, evolutions: int | None = None):
        """Create an Eca from a file written by save() (config + seed) or save_init_state() (seed only).

        Args:
            path (str): File to read.
            rule_number (int | None): Overrides the saved rule (seed-only files default to 22).
            evolutions (int | None): Overrides the saved number of generations.
        Returns:
            Eca: New instance with init_state loaded, ready for evolution().
        Raises:
            ValueError: If the file is malformed or the stored hash does not match the seed.
        """
        payload, meta = cls.read_file(path)
        meta = meta or {}
        eca = cls(rule_number if rule_number is not None else meta.get("rule_number", 22))
        eca.set_init_state(payload, expected_size=meta.get("size"))

        stored_hash = meta.get("init_state_hash")
        if stored_hash and eca.init_state_hash(len(stored_hash)) != stored_hash:
            raise ValueError(f"Seed hash mismatch in {path}: file says {stored_hash}, "
                             f"data gives {eca.init_state_hash(len(stored_hash))}.")

        eca.size = len(eca.init_state)
        eca.evolutions = evolutions if evolutions is not None else meta.get("evolutions")
        eca.init_method = meta.get("init_method") or "file"
        eca.print_method = meta.get("print_method") or "pyplot"
        eca.seed = meta.get("seed")
        if meta.get("pixel_size") is not None:
            eca.pixel_size = meta["pixel_size"]
        if meta.get("cell_color_1") is not None:
            eca.cell_color_1 = meta["cell_color_1"]
        if meta.get("rdensity") is not None:
            eca._rdensity = meta["rdensity"]   # bypass setter so the loaded seed is not re-randomized
        eca.history = []
        eca.logger.info("from_file: loaded rule %s, %d cells, hash %s from %s",
                        eca.rule_number, eca.size, eca.init_state_hash(), path)
        return eca

    def __init__(self, rule_number=22):
        self.logger = logging.getLogger(self.__class__.__name__)
        self.logger.setLevel(log_level(self._FUNCTION_LOG_LEVELS.get('__init__', logging.INFO)))
        self.rule_number = rule_number
        self.size = None
        self.evolutions = None
        self.history = None
        self.init_method = None
        self.print_method = None
        self.init_state = None
        self.seed = None
        self.init_array = None
        self.cell_color_1 = 0 
        self.pixel_size = 1
        self.rdensity = 0.001
        self.logger = logging.getLogger(self.__class__.__name__)
         # default color black

    def define_evolution_config(
        self,
        size,
        evolutions,
        init_method="single_cell",
        print_method="pyplot",
        seed="01011001010",
    ):
        """Initialize evolution configuration parameters
        Args:
            size (int): Size of the cellular automa array.
            evolutions (int): Number of desired evolutions.
            init_method (string): Initialization method for the cellular automaton.
            print_method (string): Method to print or visualize the automaton.

        Returns:
            None

        """
        self.size = size
        self.evolutions = evolutions
        self.history = []
        self.init_method = init_method
        self.print_method = print_method
        # Initialize the state based on the chosen method
        if init_method == "single_cell":
            self.init_state = self.init_one()
        elif init_method == "single_cell_zero":
            self.init_state = self.init_zero()
        elif init_method == "random":
            self.init_state = self.init_random()
        elif init_method == "seed":
            self.seed = seed
            self.init_state = self.init_seed(seed)
        elif init_method == "seed_zero":
            self.seed = seed
            self.init_state = self.init_seed_zero(seed)

    def init_one(self):
        """Initialize the cellular automaton with a single active cell.

        Returns:
            np.ndarray: Initial state array with a single active cell.

        """
        init_state = np.zeros(self.size, dtype=np.uint8)

        #init_state[0] = 1
        init_state[self.size // 2] = 1

        return init_state

    def init_zero(self):
        """Initialize the cellular automaton with all cells inactive.

        Returns:
            np.ndarray: Initial state array with all cells inactive.

        """
        init_state = np.ones(self.size, dtype=np.uint8)
        init_state[self.size // 2] = 0
        self.logger.debug(f"Initialized zero state: {init_state}")
        return init_state

    def init_random(self, rdensity=None):
        
        """Initialize the cellular automaton with a random state.

        Args:
            rdensity (float): Density of random 1s in the initial state.

        Returns:
            np.ndarray: Initial state array with random values.

        """
        #return np.random.choice([0, 1], size=self.size, p=[rdensity, 1 - rdensity])
        if rdensity is not None:
            self.rdensity = rdensity
        self.logger.debug(f"Initializing random state with rdensity {self.rdensity}")

        arr = (np.random.random(self.size) < self.rdensity).astype(int)
        num_ones = np.sum(arr)
        
        self.logger.debug(f"Number of ones in random array: {num_ones}")

        return arr
    
    def init_seed(self, seed):
        """Initialize the cellular automaton with a seed string.

        Args:
            seed (str): A string of 0s and 1s representing the initial state.

        Returns:
            np.ndarray: Initial state array based on the seed string.

        """
        # Define the position to insert the seed
        pos = (self.size - len(seed)) // 2
        # Create the initial state array
        init_state = np.zeros(self.size, dtype=np.uint8)
        # create seed array
        #seed_array = np.fromstring(seed, dtype=np.uint8) - ord("0")
        seed_array = np.frombuffer(seed.encode(), dtype=np.uint8) - ord("0")
        # insert seed array into initial state
        init_state[pos : pos + len(seed)] = seed_array
        return init_state

    def init_seed_zero(self, seed):
        """Initialize the cellular automaton with a seed string.

        Args:
            seed (str): A string of 0s and 1s representing the initial state.

        Returns:
            np.ndarray: Initial state array based on the seed string.

        """
        # Define the position to insert the seed
        pos = (self.size - len(seed)) // 2
        # Create the initial state array
        init_state = np.ones(self.size, dtype=np.uint8)
        # create seed array
        seed_array = np.fromstring(seed, dtype=np.uint8) - ord("0")
        # insert seed array into initial state
        init_state[pos : pos + len(seed)] = seed_array
        print(init_state)
        return init_state

    def next_evolution(self, array):
        """Computes the next state of the cellular automaton.
        Make array 'A' by shifting 'B' one position to the left.
        Uses the rule defined in dict_rules to compute the next state.

        Args:
            array (np.ndarray): Current state array.

        Returns:
            np.ndarray: Next state array after applying the rule.

        """
        # Create array 'B' by shifting 'A' one position to the left.
        r = np.concatenate((array[1:], [array[0]]))
        # Create array 'C' by shifting 'A' one position to the right.
        p = np.concatenate(([array[-1]], array[:-1]))
        return self.dict_rules[self.rule_number](p, array, r)

    def evolution(self, start_array=None):
        """Evolves the cellular automaton for a specified
        number of generations (defined by self.evolutions).
        start_array (numpy.ndarray): The initial state of the cellular automaton.

        Args:
            start_array (np.ndarray): Initial state array.
            steps (int): Number of evolution steps.

        Returns:
            list: List of np.ndarray representing the history of states.

        """
        # Measure the initial time
        initial_time = time.time()
        # If start_array is None, use self.init_state if set, else fall back to random
        if start_array is None:
            if self.init_state is not None:
                start_array = self.init_state
            else:
                start_array = self.init_random()

        self.init_array = start_array
            
        # Create history list (matrix)
        self.history = [start_array]
        # Create current array
        current_array = start_array

        self.logger.debug(
            f"Starting evolution with size {self.size},evolutions {self.evolutions}, rdensity {self.rdensity}")
        self.logger.debug(f"initial state: {start_array if start_array is not None else self.init_state}")                
        # Iterate through the specified number of evolutions
        for _ in range(self.evolutions -1 ):
            current_array = self.next_evolution(current_array)
            self.history.append(current_array)
        # Measure the final time
        final_time = time.time()

        self.logger.debug(f"Evolution execution time: {final_time - initial_time:.6f} seconds")
        
        return self.history

    def print_history(self):
        """Prints the history of states in the cellular automaton."""
        if self.print_method == "pyplot":
            return self.__print_pyplot()
        elif self.print_method == "png":
            return self._print_img()
        elif self.print_method == "png_file":
            return self._print_img(save_file=True)
        else:
            for step in self.history:
                print(step)

    def __print_pyplot(self):
        """Visualizes the history of states in the cellular automaton using matplotlib."""
        plt.imshow(self.history, cmap="binary", aspect="auto")
        plt.title(f"Evolution of Rule {self.rule_number}")
        plt.show()

    def _print_img(self,save_file=False):
        file_name = f"CA_history_rule_{self.rule_number}.png"
        image_data = np.array(self.history)
        if self.cell_color_1 == 0:
            # Invert colors: 1 becomes black (0), 0 becomes white (255)
            scaled_data = ((1 - image_data) * 255).astype(np.uint8)
        else:
            scaled_data = (image_data * 255).astype(np.uint8)
        image = Image.fromarray(scaled_data, mode="L")
        
        self.logger.info(f"Image generated: {file_name}")
        if save_file:
            self.image_file = file_name
            image.save(file_name)
        return image


    def to_string(obj):
        """
        Returns a string representation of an object, showing all its
        instance variables and their values.

        Args:
            obj: The object to convert to a string.

        Returns:
            A formatted string with the object's class name and its attributes.
        """
        # Get the class name of the object
        class_name = obj.__class__.__name__

        # Get the dictionary of instance variables
        attributes = vars(obj)

        # Format the attributes into a readable string
        attr_list = [f"{key}={repr(value)}" for key, value in attributes.items()]
        attrs_str = ", ".join(attr_list)

        # Combine the class name and attributes
        return f"{class_name}({attrs_str})"
    def fractal_dimension_1d(self, y, max_box_size=None, save_path="fractal_dimension_1d.png", return_b64=False):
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

        #plt.show()

        b64_fractal = None
        if return_b64:
            import io as _io, base64 as _b64
            buf = _io.BytesIO()
            fig.savefig(buf, format="png", bbox_inches='tight', dpi=150)
            buf.seek(0)
            b64_fractal = "data:image/png;base64," + _b64.b64encode(buf.getvalue()).decode()

        plt.close(fig)
        return fractal_dim, b64_fractal
        

    def print_histogram(self, numpy_array, finding_value=1, save_file=False, filename=None, title=None, return_b64=False, get_dimension=False):
        """
        Counts occurrences of `finding_value` row by row in a 2D numpy array,
        logs the row counts, and saves a histogram/plot of occurrences per row.

        If get_dimension=True, also computes and prints the box-counting fractal
        dimension of the row_counts signal via fractal_dimension_1d().
        """
        # 1. Guarantee numpy array conversion & check dimensions
        arr = np.asarray(numpy_array)
        if arr.ndim != 2:
            raise ValueError(f"Expected 2D array, but got shape {arr.shape}")

        # 2. Get rule number safely (defaults to 'unknown' if not set)
        rule_num = getattr(self, 'rule_number', 'unknown')
        if filename is None:
            file_name = f"CA_histogram_rule_{rule_num}.png"
        else:
            file_name = filename

        # 3. Count occurrences per row across axis 1
        row_counts = np.sum(arr == finding_value, axis=1)
        
        # 4. Cast count to native Python int to avoid logger/JSON serialization errors
        histogram = {int(row_idx): int(count) for row_idx, count in enumerate(row_counts)}
        
        if hasattr(self, 'logger') and self.logger:
            self.logger.debug(f"Row-by-row occurrence of {finding_value}: {histogram}")
        else:
            self.logger.debug(f"Row-by-row occurrence of {finding_value}: {histogram}")
        
        # 5. Build and save plot
        fig, ax = plt.subplots(figsize=(10, 5))
        rows = np.arange(len(row_counts))
        
        ax.plot(rows, row_counts, color='crimson', linewidth=1.5, label=f"Value '{finding_value}' Count")
        ax.set_xlabel("Row / Step Index")
        ax.set_ylabel(f"Occurrences of {finding_value}")
        _title = title if title else f"Row-wise Frequency of {finding_value} (Rule {rule_num})"
        ax.set_title(_title)
        ax.grid(True, linestyle='--', alpha=0.6)
        ax.legend()

        b64_image = None
        if save_file:
            fig.savefig(file_name, bbox_inches='tight', dpi=300)
            self.logger.debug(f"Histogram saved to {file_name}")

        if return_b64:
            import io as _io, base64 as _b64
            buf = _io.BytesIO()
            fig.savefig(buf, format="png", bbox_inches='tight', dpi=150)
            buf.seek(0)
            b64_image = "data:image/png;base64," + _b64.b64encode(buf.getvalue()).decode()

        plt.close(fig)

        # 6. Optionally compute fractal dimension of the 1D row-counts signal
        fractal_dim = None
        b64_fractal = None
        if get_dimension:
            dim_save_path = file_name.replace(".png", "_fractal_dimension.png") if save_file else None
            fractal_dim, b64_fractal = self.fractal_dimension_1d(
                row_counts.astype(float),
                save_path=dim_save_path,
                return_b64=return_b64,
            )
            print(f"Fractal dimension of row-counts signal: {fractal_dim:.4f}")

        return histogram, b64_image, fractal_dim, b64_fractal