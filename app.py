import os
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Any

import cv2
import numpy as np
import tifffile
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

WORKSPACE = Path(os.environ.get("PATCH_WORKSPACE", Path(__file__).parent / "work")).resolve()
WORKSPACE.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="PATCH (Partitioning & Annotation of Tissue via Clustering & Histology)")


@dataclass
class Session:
    session_id: str
    root: Path
    source_path: Path
    axes: str
    full_shape: tuple
    preview_rgb: np.ndarray
    labels: np.ndarray
    groups: Dict[int, Dict[str, Any]] = field(default_factory=dict)


SESSIONS: Dict[str, Session] = {}


def read_image_2d_rgb(path: Path) -> tuple[np.ndarray, str, tuple]:
    if path.suffix.lower() in {".tif", ".tiff"} and ".ome" in path.name.lower() or path.suffix.lower() in {".tif", ".tiff"}:
        with tifffile.TiffFile(path) as tf:
            series = tf.series[0]
            axes = series.axes
            arr = series.asarray()
            full_shape = arr.shape
            # Collapse leading non-spatial axes (e.g., T, Z) to first slice
            while arr.ndim > 3:
                arr = arr[0]
            if arr.ndim == 3 and axes.endswith("CYX") or (arr.shape[0] <= 8 and arr.shape[0] < arr.shape[-1]):
                arr = np.moveaxis(arr, 0, -1)
            if arr.ndim == 2:
                rgb = np.repeat(arr[..., None], 3, axis=-1)
            else:
                rgb = arr[..., :3]
            if rgb.dtype != np.uint8:
                lo, hi = np.percentile(rgb, [1, 99])
                rgb = np.clip((rgb - lo) / max(hi - lo, 1e-6) * 255.0, 0, 255).astype(np.uint8)
            return np.ascontiguousarray(rgb), axes, full_shape

    bgr = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if bgr is None:
        raise ValueError(f"Unsupported or unreadable image: {path.name}")
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    return rgb, "YXC", rgb.shape


class FinetuneRequest(BaseModel):
    mode: str = "expand_local"  # expand_local | expand_global | boundary_snap
    margin_px: int = 48
    color_weight: float = 0.75
    strokes_b64: str


@app.post("/api/session")
async def create_session(file: UploadFile = File(...)):
    sid = uuid.uuid4().hex[:12]
    sdir = WORKSPACE / sid
    sdir.mkdir(parents=True, exist_ok=True)
    src = sdir / (file.filename or "slide.tif")
    src.write_bytes(await file.read())

    try:
        rgb, axes, full_shape = read_image_2d_rgb(src)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    h, w = rgb.shape[:2]
    max_side = 2048
    scale = min(1.0, max_side / max(h, w))
    preview = cv2.resize(rgb, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA) if scale < 1.0 else rgb
    cv2.imwrite(str(sdir / "preview.jpg"), cv2.cvtColor(preview, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])

    labels = np.zeros(preview.shape[:2], dtype=np.uint16)
    SESSIONS[sid] = Session(sid, sdir, src, axes, full_shape, preview, labels)
    return {
        "session_id": sid,
        "axes": axes,
        "full_shape": full_shape,
        "preview_size": [preview.shape[1], preview.shape[0]],
        "preview_url": f"/api/session/{sid}/preview.jpg",
    }


@app.get("/api/session/{sid}/preview.jpg")
def get_preview(sid: str):
    s = SESSIONS.get(sid)
    if not s:
        raise HTTPException(status_code=404, detail="Session not found")
    return FileResponse(s.root / "preview.jpg", media_type="image/jpeg")


@app.post("/api/session/{sid}/finetune")
def finetune_session(sid: str, req: FinetuneRequest):
    s = SESSIONS.get(sid)
    if not s:
        raise HTTPException(status_code=404, detail="Session not found")
    # Decode strokes_b64 -> seed label map (uint16), run CIELAB/texture propagation in s.preview_rgb,
    # update s.labels, and save mask PNG for the UI overlay.
    return JSONResponse({"status": "ok", "mode": req.mode})


app.mount("/", StaticFiles(directory=Path(__file__).parent, html=True), name="ui")