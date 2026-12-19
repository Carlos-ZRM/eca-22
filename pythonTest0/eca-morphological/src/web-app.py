import io
import logging
from contextlib import asynccontextmanager
from datetime import datetime
import base64
import ca_class
import ca_mm_class
import fra_count_tr_class

import cv2
import numpy as np
import uvicorn

from fastapi import Query, FastAPI, Request, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, FileSystemLoader
from pydantic import BaseModel
import os
from PIL import Image, ImageDraw


# Import the settings class from your new config file
from config import AppSettings, MorphologySettings

# --- Application Setup ---
logger = logging.getLogger("uvicorn")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("=" * 60)
    logger.info("ECA Morphological app started at %s", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    logger.info("=" * 60)
    yield
    logger.info("ECA Morphological app shut down at %s", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


app = FastAPI(lifespan=lifespan)
# Assume the templates directory is relative to the project root
# Build the Jinja2 env manually with cache_size=0 to avoid the
# Python 3.14 unhashable-tuple bug when Jinja2 >=3.2 includes globals
# dicts in its LRU cache key.
_jinja_env = Environment(
    loader=FileSystemLoader("templates"),
    autoescape=True,
    cache_size=0,
)
templates = Jinja2Templates(env=_jinja_env)

# Mount static files (CSS, JS, images, etc.)
app.mount("/static", StaticFiles(directory="static"), name="static")


# --- Pydantic Models for Input Validation ---
class MorphologicalParams(BaseModel):
    image_data: str       # base64 data URL from canvas
    operation: str        # dilation | erosion | gradation | blackhat | none
    kernel: str           # small | large
    iterations: int = 1
    pixel_size: int = 1



class FindTrianglesParams(BaseModel):
    image_data: str       # base64 data URL from canvas
    pixel_size: int = 1


class FilterTrianglesParams(BaseModel):
    areas: list[int] | None = None   # areas to draw; None → use `area` / draw all
    area: int | None = None          # single area (kept for compatibility)
    pixel_size: int = 1

class SimulationParams(BaseModel):
    rule: str
    cell_space: int
    num_evolutions: int
    init_method: str
    print_method: str
    density: float = 0.5
    pixel_size: int = 3
    seed: str = "0001000"
      # Default pixel size value


# --- Debug flags (set via env vars by create-local.sh) ---
_debug_lines     = os.environ.get('DEBUG_LINES',     '0') == '1'
_debug_triangles = os.environ.get('DEBUG_TRIANGLES', '0') == '1'
_debug_draw      = os.environ.get('DEBUG_DRAW',      '0') == '1'

# --- Last CA instance (stored after each /generate_image call) ---
_last_eca: ca_class.Eca | None = None
_last_fra: fra_count_tr_class.FractalCountTriangle | None = None
_last_morph_matrix: np.ndarray | None = None
_last_fra_input_bytes: bytes | None = None  # PNG analysed by the last /find_triangles

# --- API Endpoints ---


@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    """Serves the main HTML page and passes the config lists from the AppSettings class."""
    return templates.TemplateResponse(
        request,
        "index.html",
        context={
            "rules": AppSettings.CELLULAR_AUTOMATA_RULES,
            "init_methods": AppSettings.CELLULAR_AUTOMATA_INIT_METHODS,
            "print_methods": AppSettings.CELLULAR_AUTOMATA_PRINT_METHODS,
            "morphology_operations": MorphologySettings.MORPHOLOGY_OPERATIONS,
            "kernel_options": list(MorphologySettings.KERNEL_OPTIONS.keys()),
            "debug_lines": _debug_lines,
            "debug_triangles": _debug_triangles,
            "debug_draw": _debug_draw,
        },
    )


@app.post("/generate_image")
async def generate_image(params: SimulationParams):
    """
    Receives parameters, generates a CA evolution image,
    and returns it as a Base64-encoded data URL.
    """
    eca_rule_number = int(params.rule)
    eca_size = int(params.cell_space)
    eca_evolutions = int(params.num_evolutions)
    eca_init_method = params.init_method
    eca_print_method = params.print_method
    eca_density = float(params.density)
    eca = ca_class.Eca(rule_number=eca_rule_number)
    eca.define_evolution_config(
        size=eca_size, 
        evolutions=eca_evolutions, 
        print_method=eca_print_method, 
        init_method=eca_init_method,
        seed=params.seed if params.seed else "0001000"
    )
    
    # Per-method init overrides (after define_evolution_config sets the default)
    if eca_init_method == "random":
        eca.init_state = eca.init_random(rdensity=eca_density)
    # from_file is handled by the dedicated /generate_image_from_file endpoint

    eca.evolution()
    global _last_eca
    _last_eca = eca

    pixel_size = max(1, min(15, params.pixel_size))

    # Generate raw image (pixel_size=1) — used as input for morphological ops
    eca.set_pixel_size(1)
    img_raw = eca.print_history()

    # Scale for display
    if pixel_size > 1:
        img_display = img_raw.resize(
            (img_raw.width * pixel_size, img_raw.height * pixel_size), Image.NEAREST
        )
    else:
        img_display = img_raw

    def to_data_url(img):
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()

    return {
        "image_data": to_data_url(img_display),
        "raw_image_data": to_data_url(img_raw),
    }


@app.get("/get_init_state")
async def get_init_state_endpoint():
    """
    Returns the initial state of the last CA simulation as a packed binary file.
    Each bit represents one cell (1 = alive, 0 = dead), packed 8 cells per byte.
    A 4-byte little-endian header carries the original cell count so the reader
    can unpack exactly the right number of bits. A JSON config trailer (rule, size,
    evolutions, ...) follows the bits; Eca.from_file reads it, set_init_state ignores it.
    """
    from fastapi.responses import Response as FastAPIResponse
    if _last_eca is None:
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=404, content={"error": "No simulation run yet. Generate a simulation first."})

    # Seed (4-byte LE cell count + packed bits) followed by the config trailer
    # (rule, size, evolutions, ...) — same format as Eca.save / Eca.save_init_state.
    binary_payload = _last_eca.to_bytes()
    cell_count = len(_last_eca.init_state)

    filename = f"init_state_rule{_last_eca.rule_number}_{cell_count}cells_{_last_eca.init_state_hash()}.bin"
    return FastAPIResponse(
        content=binary_payload,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/generate_image_from_file")
async def generate_image_from_file(
    rule: str = Form(...),
    cell_space: int = Form(...),
    num_evolutions: int = Form(...),
    print_method: str = Form(...),
    pixel_size: int = Form(1),
    init_file: UploadFile = File(...),
):
    """
    Variant of /generate_image for init_method='from_file'.
    Receives the simulation parameters as form fields and the binary init-state
    file as a multipart upload.  Validates the file with ca_class.set_init_state,
    then runs evolution and returns the same image payload as /generate_image.
    """

    # Read and validate binary content
    binary_content = await init_file.read()
    if not binary_content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    # Decode the seed first: the cell count always comes from the file itself, so a
    # Cell space field that doesn't match the file is no longer an error.
    try:
        state = ca_class.Eca().set_init_state(binary_content)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Invalid init-state file: {exc}")
    file_config = ca_class.Eca.split_bytes(binary_content)[1] or {}
    if int(cell_space) != len(state):
        logger.info("from_file: Cell space %s ignored, file has %d cells", cell_space, len(state))

    eca = ca_class.Eca(rule_number=int(rule))
    eca.define_evolution_config(
        size=len(state),
        evolutions=int(num_evolutions),
        print_method=print_method,
        init_method="from_file",
    )
    eca.init_state = state
    if file_config.get("seed") is not None:
        eca.seed = file_config["seed"]

    eca.evolution()
    global _last_eca
    _last_eca = eca

    px = max(1, min(15, pixel_size))
    eca.set_pixel_size(1)
    img_raw = eca.print_history()
    img_display = (
        img_raw.resize((img_raw.width * px, img_raw.height * px), Image.NEAREST)
        if px > 1 else img_raw
    )

    def to_data_url(img):
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()

    return {
        "image_data": to_data_url(img_display),
        "raw_image_data": to_data_url(img_raw),
        # Values actually used, so the page can update its fields
        "rule": eca.rule_number,
        "cell_space": len(eca.init_state),
        "num_evolutions": eca.evolutions,
        "file_config": file_config or None,
    }


@app.post("/find_triangles")
async def find_triangles(params: FindTrianglesParams):
    """
    Receives a base64 canvas image, runs FractalCountTriangle to detect
    and colour-code triangular structures, and returns the annotated image.
    """
    import os as _os

    # Decode incoming canvas image
    header, encoded = params.image_data.split(",", 1)
    img_bytes = base64.b64decode(encoded)

    # Fixed temp filenames in the working directory
    tmp_input  = "_web_fra_input.png"
    tmp_result = "result_triangle_" + tmp_input

    with open(tmp_input, "wb") as f:
        f.write(img_bytes)

    try:
        fra = fra_count_tr_class.FractalCountTriangle(image_path=tmp_input)
        fra.read_image()
        fra.count_lines_for()
        fra.count_triangles_for()
        fra.draw_triangles()

        global _last_fra, _last_morph_matrix, _last_fra_input_bytes
        _last_fra = fra
        _last_fra_input_bytes = img_bytes
        # Store the input image as the morph matrix so the histogram
        # always reflects the image that was actually analysed.
        # Normalize to 0/1: fra.binary_image is raw grayscale (0=black/line, 255=white/bg).
        # print_histogram counts pixels == 1, so map black→1, white→0.
        _raw = fra.binary_image
        if _raw.ndim == 3:
            _raw = _raw.mean(axis=2).astype(np.uint8)  # flatten RGBA/RGB → grey
        _last_morph_matrix = (_raw == 0).astype(np.uint8)  # 1 where line pixels

        result_img = Image.open(tmp_result).convert("RGBA")
    finally:
        if _os.path.exists(tmp_input):  _os.remove(tmp_input)
        if _os.path.exists(tmp_result): _os.remove(tmp_result)

    pixel_size = max(1, min(15, params.pixel_size))
    if pixel_size > 1:
        result_img = result_img.resize(
            (result_img.width * pixel_size, result_img.height * pixel_size),
            Image.NEAREST
        )

    # Also produce raw (pixel_size=1) for chaining
    raw_img = Image.open(io.BytesIO(img_bytes)).convert("RGBA")

    def to_data_url(img):
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()

    return {
        "image_data":     to_data_url(result_img),
        "raw_image_data": to_data_url(raw_img),
        "triangle_count": len(fra.histogram_triangles),
    }

@app.get("/triangle_area_histogram")
async def triangle_area_histogram():
    """
    Histogram of the triangles found by the last /find_triangles call:
    [{area, occurrences}, ...] sorted by area.
    """
    if _last_fra is None:
        raise HTTPException(status_code=400, detail="Run Find Triangles first.")
    counts = _last_fra.get_area_counts()
    return {
        "total": len(_last_fra.histogram_triangles),
        "histogram": [{"area": a, "occurrences": n} for a, n in counts.items()],
    }


@app.post("/filter_triangles")
async def filter_triangles(params: FilterTrianglesParams):
    """
    Redraw the triangles of the last /find_triangles call, keeping only those
    whose area is in params.areas (or equals params.area); all when neither is given.
    """
    import os as _os

    if _last_fra is None or _last_fra_input_bytes is None:
        raise HTTPException(status_code=400, detail="Run Find Triangles first.")

    tmp_input  = "_web_fra_filter_input.png"
    tmp_result = "result_triangle_" + tmp_input
    with open(tmp_input, "wb") as f:
        f.write(_last_fra_input_bytes)

    try:
        # draw_triangles() reads the base image from image_path
        _last_fra.image_path = tmp_input
        if params.areas is not None:
            selected = sorted({int(a) for a in params.areas})
        elif params.area is not None:
            selected = [int(params.area)]
        else:
            selected = None
        # draw_triangles compares areas as strings
        _last_fra.draw_triangles(
            filter_triangle_area=None if selected is None else [str(a) for a in selected]
        )
        result_img = Image.open(tmp_result).convert("RGBA")
        result_img.load()
    finally:
        if _os.path.exists(tmp_input):  _os.remove(tmp_input)
        if _os.path.exists(tmp_result): _os.remove(tmp_result)

    pixel_size = max(1, min(15, params.pixel_size))
    if pixel_size > 1:
        result_img = result_img.resize(
            (result_img.width * pixel_size, result_img.height * pixel_size),
            Image.NEAREST
        )

    buf = io.BytesIO()
    result_img.save(buf, format="PNG")
    if selected is None:
        shown = len(_last_fra.histogram_triangles)
    else:
        counts = _last_fra.get_area_counts()
        shown = sum(counts.get(a, 0) for a in selected)
    return {
        "image_data": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(),
        "areas": selected,
        "triangle_count": shown,
    }


@app.post("/generate_morphological")
async def generate_morphological(params: MorphologicalParams):
    """
    Receives a base64 canvas image and morphological parameters,
    applies the selected operation via OpenCV, and returns the result
    as a Base64-encoded data URL.
    """
    # Decode base64 image from canvas
    header, encoded = params.image_data.split(",", 1)
    img_bytes = base64.b64decode(encoded)
    np_arr = np.frombuffer(img_bytes, np.uint8)
    img = cv2.imdecode(np_arr, cv2.IMREAD_GRAYSCALE)

    print("Morphological operation:", params.operation)
    kernel = MorphologySettings.KERNEL_OPTIONS.get(params.kernel, MorphologySettings.KERNEL_SMALL)
    iterations = max(1, params.iterations)
    pixel_size = max(1, min(15, params.pixel_size))

    # Same operations as EcaMm, through ca_mm_class.apply_morphology so the
    # periodic (wrap) boundary fix (FIX_BOUNDRY_CON) applies in the web app too.
    morph_ops = {
        "dilation": cv2.MORPH_DILATE,
        "erosion": cv2.MORPH_OPEN,
        "gradation": cv2.MORPH_GRADIENT,
        "blackhat": cv2.MORPH_BLACKHAT,
    }
    morph_op = morph_ops.get(params.operation)
    if params.operation == "none":
        # No morphology: binarize and invert 0 <-> 1 (kernel/iterations unused)
        result = ca_mm_class.invert_binarize(img)
    elif morph_op is None:
        result = img
    else:
        result = ca_mm_class.apply_morphology(img, morph_op, kernel, iterations)

    global _last_morph_matrix
    # Normalize OpenCV result (0/255) → 0/1 so print_histogram counts correctly
    _last_morph_matrix = (result == 0).astype(np.uint8)  # 1 where line/dark pixels

    # raw result (pixel_size=1) — sent back so the client can chain operations correctly
    raw_pil = Image.fromarray(result)

    # scaled result for display
    if pixel_size > 1:
        display_pil = raw_pil.resize(
            (raw_pil.width * pixel_size, raw_pil.height * pixel_size), Image.NEAREST
        )
    else:
        display_pil = raw_pil

    def to_data_url(img):
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()

    return {
        "image_data": to_data_url(display_pil),
        "raw_image_data": to_data_url(raw_pil),
    }


@app.get("/get_histograms")
async def get_histograms(get_fractal_dim: bool = Query(False, alias='get-fractal-dim')):
    """
    Generate the three histogram images and return them as base64 data URLs.

    Image 1 – CA history row-wise frequency  (eca.print_histogram(eca.history))
    Image 2 – Morphological matrix frequency (eca.print_histogram(morph_matrix, finding_value=1))
    Image 3 – Triangle area scatter chart    (fra.get_histogram_triangles())
    """
    result = {}

    # ── Image 1: CA history histogram ────────────────────────────────────────
    if _last_eca is not None and _last_eca.history is not None:
        try:
            import numpy as _np
            history_arr = _np.array(_last_eca.history)
            _, b64, dim, b64_dim = _last_eca.print_histogram(
                history_arr,
                finding_value=1,
                save_file=False,
                title=f"CA History — Row-wise 1s (Rule {_last_eca.rule_number})",
                return_b64=True,
                get_dimension=get_fractal_dim,
            )
            result["hist_ca"] = b64
            result["fractal_dim_ca"] = round(float(dim), 4) if dim is not None else None
            result["fractal_dim_ca_img"] = b64_dim
        except Exception as exc:
            logger.warning("hist_ca failed: %s", exc)
            result["hist_ca"] = None
    else:
        result["hist_ca"] = None

    # ── Image 2: Morphological matrix histogram ───────────────────────────────
    if _last_eca is not None and _last_morph_matrix is not None:
        try:
            _, b64, dim, b64_dim = _last_eca.print_histogram(
                _last_morph_matrix,
                finding_value=0,
                save_file=False,
                title="Morphological Matrix — Row-wise 0s",
                return_b64=True,
                get_dimension=get_fractal_dim,
            )
            result["hist_morph"] = b64
            result["fractal_dim_morph"] = round(float(dim), 4) if dim is not None else None
            result["fractal_dim_morph_img"] = b64_dim
        except Exception as exc:
            logger.warning("hist_morph failed: %s", exc)
            result["hist_morph"] = None
    else:
        result["hist_morph"] = None

    # ── Image 3: Triangle area scatter ────────────────────────────────────────
    if _last_fra is not None and len(_last_fra.histogram_triangles) > 0:
        try:
            b64 = _last_fra.get_histogram_triangles(return_b64=True)
            result["hist_triangles"] = b64
        except Exception as exc:
            logger.warning("hist_triangles failed: %s", exc)
            result["hist_triangles"] = None
    else:
        result["hist_triangles"] = None

    return result


if __name__ == "__main__":
    # Run options (both include timestamps via log_config.json):
    #   python web-app.py
    #   uvicorn web-app:app --reload --log-config log_config.json
    uvicorn.run(app, host="127.0.0.1", port=8000, log_config="log_config.json")