"""ECA class for elementary cellular automata."""

import time

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
import logging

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
        self.logger.info("set_init_state: init_state loaded — %d cells, ones=%d, zeros=%d, first10=%s",
                         cell_count, int(state.sum()), int((state == 0).sum()), state[:10].tolist())
        return self.init_state

    def __init__(self, rule_number=22):
        self.logger = logging.getLogger(self.__class__.__name__)
        self.logger.setLevel(self._FUNCTION_LOG_LEVELS.get('__init__', logging.DEBUG))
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
        self.logger.info(f"Initialized zero state: {init_state}")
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
        seed_array = np.fromstring(seed, dtype=np.uint8) - ord("0")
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

        self.logger.info(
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
    def print_histogram(self, numpy_array, finding_value=1, save_file=False, filename=None, title=None, return_b64=False):
        """
        Counts occurrences of `finding_value` row by row in a 2D numpy array,
        logs the row counts, and saves a histogram/plot of occurrences per row.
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
        return histogram, b64_image