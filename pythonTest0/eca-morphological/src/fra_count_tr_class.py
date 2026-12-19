from random import random
from PIL import Image, ImageDraw
import numpy as np
import logging

from config import log_level

logging.basicConfig(level=logging.INFO, 
        format='%(name)s - %(funcName)s - %(levelname)s - %(message)s')


class FractalCountTriangle:
    _FUNCTION_LOG_LEVELS = {
        '__init__':          logging.INFO,
        'read_image':        logging.INFO,
        'count_lines_for':   logging.INFO,
        'count_triangles':   logging.INFO,
        'draw_lines':        logging.INFO,
        'count_triangles_for': logging.DEBUG,
        'draw_triangles':    logging.INFO,
    }
    def __init__(
        self,
        start_size=3,
        image_path="",
        one_pixel_color=(255, 255, 255),
        zero_pixel_color=(0, 0, 0),
    ):
        self.logger = logging.getLogger(self.__class__.__name__)
        self.logger.setLevel(log_level(self._FUNCTION_LOG_LEVELS.get('__init__', logging.INFO)))
        self.histogram_lines = {}
        self.image_path = image_path
        self.one_pixel_color = one_pixel_color
        self.zero_pixel_color = zero_pixel_color
        self.binary_image = None
        self.line_value_search = False
        self.histogram_triangles = []
        self.histogram_colors = {}

    def read_image(self):
        """Reads the image from the specified path and converts it to a binary format."""
        self.logger.setLevel(log_level(self._FUNCTION_LOG_LEVELS.get('read_image', logging.INFO)))
        try:
            with Image.open(self.image_path) as img:
                self.binary_image = np.array(img)
                # Create a binary image based on the specified colors
                return self.binary_image
        except Exception as e:
            self.logger.error(f"Error reading image: {e}")
            return None

    def count_lines_for(self):
        self.logger.setLevel(log_level(self._FUNCTION_LOG_LEVELS.get('count_lines_for', logging.INFO)))
        # Get the dimensions of the binary image
        rows, cols = self.binary_image.shape
        self.logger.debug(f"Image shape: {rows}x{cols}")
        list_lines = []
        for x in range(rows):
        #for x in range(69,70):
            # Set the starting column index for the current row
            y = 0
            # Set the list of lines for the current row to an empty list
            list_lines = []
            self.logger.debug(f"Processing row {x}")
            line_start = None
            line_end = None
            while y < cols:
                # Get the value of the current pixel in the binary image
                value = self.binary_image[x, y]
                self.logger.debug(f" |Processing pixel at ({x}, {y}): {value}")
                # Check if the current pixel value is different from the line value we are searching for

                if value == self.line_value_search:

                    line_start = y
                    line_end = y
                    self.logger.debug(f"     || y value {y} {value}")
                    # Increment y to continue searching for the end of the line
                    y += 1
                    while y < cols and (line_end is not None) :
                        next_value = self.binary_image[x, y]
                        self.logger.debug(f"     || yy value {y} {next_value}")
                        if next_value == self.line_value_search:
                            # If next pixel is the same as the line value, update the end of the line
                            line_end = y
                        else:
                            # 1. Check if is a single point
                            # If next pixel is different, we have found the end of the line or a single point
                            if line_start == line_end:
                                self.logger.debug(f"     ||Found a single point at ({x}, {y}, {next_value})")
                            else:
                            # 2, Check end of line on right side right pixel is different) 
                                self.logger.debug(f"     ||Found a line from  s1 ({x}, {line_start}) to ({x}, {line_end})")
                                self.logger.debug(f"     ||End line at {y} ")
                                list_lines.append((line_start, line_end))
                            line_start = None
                            line_end = None
                        y += 1
                    #if line_start is not None and line_end is cols - 1:
                    #    self.logger.debug(f"     ||Found a line from s2 ({x}, {line_start}) to ({x}, {line_end})")
                    #    self.logger.debug(f"     ||End line at {y} ")
                    #    list_lines.append((line_start, line_end))
                    if line_start is not None and line_end == (cols - 1):
                        self.logger.debug(f"     ||Found a line from s3 ({x}, {line_start}) to ({x}, {line_end})")
                        self.logger.debug(f"     ||End line at {y} ")
                        list_lines.append((line_start, line_end))
                    y += 1
                y += 1

                    
                    # Found a pixel that matches the line value we are searching for, so we need to find the start and end of the line
            # After processing all pixels in the row, we need to check if there are any lines that wrap around the row (i.e., lines that start at the beginning of the row and end at the end of the row). If such lines exist, we need to merge them into a single line.
            # Check end line conditions.
            if len(list_lines) > 0:
                self.logger.debug(f"            ||| Checking for wrap-around lines in row {x}: {list_lines} (Count: {len(list_lines)})")
                # Take first and last lines to check if they wrap around the row
                first_line = list_lines[0] if list_lines else None
                last_line = list_lines[-1] if list_lines else None

                # Check start of first line and end of last line to see if they wrap around the row
                if first_line[0] == 0 and last_line[1] == cols - 1:
                    self.logger.debug(f"     ||Found a line that wraps around the row {x}: {first_line} to {last_line}")
                    # Merge the first and last lines into a single line
                    merged_line = (last_line[0], first_line[1])
                    self.logger.debug(f"     ||Merged line: {merged_line}")

                    list_lines = [merged_line] + list_lines[1:-1]
                    self.logger.debug(f"     ||Merged line m1: {merged_line}")
                elif  last_line[1] == cols - 1 and  self.binary_image[x, 0] == self.line_value_search:
                    self.logger.debug(f"     ||Found a line that wraps around the row {x}: 0 to {last_line}")
                    merged_line = (last_line[0], 0)
                    list_lines = [merged_line] + list_lines[0:-1]
                    self.logger.debug(f"     ||Merged line m2: {merged_line}")
                #elif first_line[0] == 0 and  self.binary_image[x,  cols - 1] == self.line_value_search:
                #    self.logger.debug(f"     ||Found a line that wraps around the row {x}: 0 to {last_line}")
                #    merged_line = ( cols - 1 ,first_line[0])
                #    list_lines = [merged_line] + list_lines[1:-1]
                #    self.logger.debug(f"     ||Merged line: {merged_line}")
                

                    
            self.histogram_lines[x] = list_lines
            self.logger.debug(f"List of lines found {x}: {list_lines}, value search {self.line_value_search}")
            self.logger.debug(f"Row {x}: {len(list_lines)} line(s) found")
        self.logger.debug(f"Final histogram of lines by row: {self.histogram_lines}")


    def draw_lines(self):
        self.logger.setLevel(log_level(self._FUNCTION_LOG_LEVELS.get('draw_lines', logging.INFO)))
        img_result = Image.open(self.image_path).convert("RGBA")
        rows, cols = self.binary_image.shape

        draw = ImageDraw.Draw(img_result)

        for x in self.histogram_lines:
            for line in self.histogram_lines[x]:
                start_col, end_col = line
                if start_col > end_col:
                    draw.line([(start_col, x), (cols-1, x)], fill="red", width=1)
                    draw.line([(0, x), (end_col, x)], fill="red", width=1)
                else:
                    draw.line([(start_col, x), (end_col, x)], fill="red", width=1)
            if x % 10 == 0:
                draw.point((cols - 1, x), fill="yellow")

        img_result.save("result_" + self.image_path)

    def check_last_pixel(self, line, y):
        x = line[0]+1
        if y < self.binary_image.shape[0] - 1:
            next_pixel = self.binary_image[y + 1, x]
            if next_pixel == self.line_value_search:
                return (x, x)

    def count_triangles_for(self):
        self.logger.setLevel(log_level(self._FUNCTION_LOG_LEVELS.get('count_triangles_for', logging.INFO)))
        # Implement the logic to count lines based on the histogram of lines
        # Get the histogram of lines
        lines = self.histogram_lines.copy()
        # Get the dimensions of the binary image
        rows, cols = self.binary_image.shape
        self.logger.debug(f"SHAPE")
        # Iterate through each row in the histogram of lines
        for x in lines:
            self.logger.debug(f"Processing line {x} ")
            triangle_lines = []
            list_lines = lines[x]
            debug = False
            for line in list_lines:
                is_triangle = True
                #
                #triangle_lines.append(line)
                # Determine the start and end columns of the line
                start_point_line_y = line[0]
                end_point_line_y = line[1]
                if end_point_line_y > start_point_line_y:
                    base = end_point_line_y - start_point_line_y
                else:
                    base = (cols - start_point_line_y) + end_point_line_y
                #base = base + 1
                self.logger.debug(f"Line found at row {x}, from column {start_point_line_y} to {end_point_line_y} with base {base}")

                base = base + 1

                #is_pair = True if base % 2 == 0 else False
                # Calculate the height and area of the triangle based on whether the base is even or odd
                height = (base) // 2
                area = height * (base - height + 1) 

                if base == 3 and x < rows - 1:
                    self.logger.debug(f"Found a triangle with base 3 at row {x}, from column {start_point_line_y} to {end_point_line_y}")
                    next_line = self.check_last_pixel(line, x)
                    print(f"aaaaaaa next_line {next_line}{x} {line} {start_point_line_y} {end_point_line_y}")
                    if next_line is not None:
                        triangle_lines.append(next_line)
                        #self.logger.debug(f"Found a single pixel at row {x+1}, column {next_line[0]} that matches the line value.")
                        is_triangle = True
                        debug= True
                        print 
                    else:
                        is_triangle = False
                    print(f"aaaaaaa next_line {next_line}{x} {line} {start_point_line_y} {end_point_line_y} || {debug}")
                
                #if not is_pair:
                #    area = area + 1
                xx = 1
                # For to check if the next lines in the subsequent rows form a triangle with the current line
                self.logger.debug("+++++++++++++++++++++++++++")
                # Check the next rows to see if they form a triangle with the current line
                print(f"Debug {debug}")
                for h in range(x , x+ height - 1):
                    self.logger.debug(f" h {h}")
                    # Check follow up lines in the next rows to see if they form a triangle with the current line
                    if start_point_line_y < end_point_line_y:
                        next_start_point = (start_point_line_y + xx )  % cols
                        next_end_point = (end_point_line_y - xx  )  % cols
                    else:
                        next_start_point = (start_point_line_y + xx )  % cols 
                        next_end_point = (end_point_line_y - xx  )  % cols 
                    self.logger.debug(f"    {h} , {xx} | current lines {start_point_line_y} {end_point_line_y} | {next_start_point} {next_end_point} ")

                    next__line = (next_start_point, next_end_point)
                    self.logger.debug(f"Checking for triangle at row {h+1}, expected line: {next__line}")
                    if h + 1 >= rows:
                         self.logger.debug(f"Reached the end of the image at row {h+1}, stopping triangle check.")
                         if h - x >= 2 :
                             #is_triangle = True
                             is_triangle = False
                         else:
                             is_triangle = False
                         break
                    if next__line not in lines[h+1]  :
                        is_triangle = False
                        break
                    else:
                        self.logger.debug(f"    Adding matching line at row {h+1}: {next__line}")
                        triangle_lines.append(next__line)
                        lines[h+1].remove(next__line)

                    xx += 1
                
                # if base == 3 and x < rows - 1 :
                #     next_start_point = (start_point_line_y + 1 )  % cols
                #     next_end_point = next_start_point
                #     value_next_pixel = self.binary_image[x + 1, next_start_point] 
                #     if value_next_pixel == self.line_value_search:
                #         self.logger.debug(f"Found a single pixel at row {x+1}, column {next_start_point} that matches the line value.")
                #         triangle_lines.append((next_start_point, next_start_point))
                #         is_triangle = True
                if is_triangle == False:
                    self.logger.debug(f"No triangle found for line at row {x}, from column {start_point_line_y} to {end_point_line_y}")
                    triangle_lines = []
                if is_triangle and len(triangle_lines) > 0:
                    triangle_lines.insert(0,line)
                    triangle =  { "base": base, "height": height, "lines": triangle_lines , "area": area, "row": x}
                    self.logger.debug(f"Triangle found: {triangle}")
                    self.histogram_triangles.append(triangle)
                    triangle_lines = []
                
        self.logger.info(f"Total triangles found: {len(self.histogram_triangles)}")
        self.logger.debug(f"Details of triangles found: {self.histogram_triangles}")

    def draw_triangles(self,  filter_triangle_area : list = None):
        self.logger.setLevel(log_level(self._FUNCTION_LOG_LEVELS.get('draw_triangles', logging.INFO)))
        img_result = Image.open(self.image_path).convert("RGBA")
        draw = ImageDraw.Draw(img_result)
        rows, cols = self.binary_image.shape
        for triangle in self.histogram_triangles:
            # Optional filter: only draw triangles whose area equals `size`
            area = str(triangle["area"])
            if filter_triangle_area is not None and area not in filter_triangle_area:
                continue
            self.logger.debug(f"Triangle details: {triangle}")
            
            
            if area in self.histogram_colors:
                color = self.histogram_colors[area]
            else:
                r = int(random() * 256)
                g = int(random() * 256)
                b = int(random() * 256)
                color = (r,g,b)
                self.histogram_colors[area]= color

            x = triangle["row"]
            lines = triangle["lines"]
            
            for line in lines:
                print(f"Drawing line {line} at row {x} with color {color}")
                start_col, end_col = line

                # if start_col < 0:
                #     print("Error in start_col", start_col, ":", 49 + start_col)
                #     start_col = 49 + start_col

                #     draw.line([(0, x), (end_col, x)], fill="red", width=1)
                #     draw.line([(start_col, x), (49, x)], fill="blue", width=1)
                if start_col > end_col:
                    #print("Line with border lines ", start_col, end_col)
                    draw.line([(start_col, x), (cols-1, x)], fill=color, width=1)
                    draw.line([(0, x), (end_col, x)], fill=color, width=1)
                else:
                    draw.line([(start_col, x), (end_col, x)], fill=color, width=1)
                # Draw the line at the appropriate position
                x = x + 1
        img_result.save("result_triangle_" + self.image_path)
    

    def get_area_counts(self) -> dict[int, int]:
        """Return {area: occurrences} for the triangles found, sorted by area."""
        area_counts: dict[int, int] = {}
        for triangle in self.histogram_triangles:
            area = int(triangle["area"])
            area_counts[area] = area_counts.get(area, 0) + 1
        return dict(sorted(area_counts.items()))

    def get_histogram_triangles(self, return_b64: bool = False):
        """
        Draw a scatter chart of triangle area distribution and save it as an image.

        X axis: triangle area values (unique, sorted ascending)
        Y axis: number of occurrences for each area

        """
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        # ── 1. Count occurrences per area ────────────────────────────────────
        area_counts = self.get_area_counts()

        if not area_counts:
            self.logger.warning("No triangles found  scatter chart will be empty.")

        areas       = sorted(area_counts.keys())
        occurrences = [area_counts[a] for a in areas]

        self.logger.debug(f"Triangle area distribution: {area_counts}")

        # ── 2. Build the figure ───────────────────────────────────────────────
        fig, ax = plt.subplots(figsize=(10, 6))

        # Scatter dots
        ax.scatter(areas, occurrences, color="#2563EB", zorder=3, label="area")

        # Vertical bar lines from y=0 to the dot (lollipop style)
        ax.vlines(areas, ymin=0, ymax=occurrences, colors="#93C5FD", linewidths=0.5)
        #ax.vlines(areas, ymin=0, ymax=occurrences, colors="#93C5FD", linewidths=0.5, zorder=2)

        ax.set_xlabel("Area", fontsize=13)
        ax.set_ylabel("Occurrences", fontsize=13)
        ax.set_title(f"Triangle Area Distribution", fontsize=15, fontweight="bold")

        ax.set_xticks(areas)
        ax.set_xscale("log")
        
        import matplotlib.ticker as mticker
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{int(v):,}"))
        ax.tick_params(axis="x", rotation=45)
        ax.yaxis.get_major_locator().set_params(integer=True)
        ax.grid(axis="y", linestyle="--", alpha=0.5)
        ax.set_axisbelow(True)

        plt.tight_layout()

        # ── 3. Save / return ─────────────────────────────────────────────────
        output_path = "scatter_image.png"
        fig.savefig(output_path, dpi=150)
        self.logger.debug(f"Scatter chart saved → {output_path}")

        b64_image = None
        if return_b64:
            import io as _io, base64 as _b64
            buf = _io.BytesIO()
            fig.savefig(buf, format="png", bbox_inches="tight", dpi=150)
            buf.seek(0)
            b64_image = "data:image/png;base64," + _b64.b64encode(buf.getvalue()).decode()

        plt.close(fig)
        return b64_image
