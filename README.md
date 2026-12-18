![PATCH](banner.jpeg)

# PATCH

**Partitioning & Annotation of Tissue via Clustering & Histology**

Interactive 2D tissue region identification and segmentation web application for H&E histology images (`.ome.tiff`, `.tif`/`.tiff`, `.png`, `.jpg`), built with a **FastAPI + `tifffile` + OpenCV** backend and a browser-based UI.

Users load an image at native resolution, manually paint region groups with brush/eraser/magic-fill tools, run unsupervised **K-means++ auto-segmentation**, or use **seeded auto-seg finetuning** to expand manual strokes and snap boundaries to histological edges—then export:
- **Masked Composite `.png`** (original image with translucent group overlays)
- **Label Mask `.png`** (transparent or black background)
- **Label Mask `.ome.tiff`** (when running via the HPC/FastAPI backend)
- **Region Summary `.csv`** (per-group pixel counts and area percentages)

---

## Repository Structure

```text
patch/
├── app.py              # FastAPI backend (OME-TIFF I/O, clustering, seeded finetune, exports)
├── index.html          # Browser UI (manual brush, finetune, auto-seg, split view, export)
├── requirements.txt    # Python dependencies
├── banner.jpeg          # Repository banner
└── README.md

```

---

## Key Features

* **Native-Resolution Original View:** Hardware-accelerated pan/zoom, adjustable overlay opacity, **Mask ON/OFF** (`M`), **Hold to Peek Original** (`O` or `\`), and a draggable **Split View** divider.
* **Manual-First Painting:** Create, rename, recolor, toggle, clear, and delete custom region groups using **Brush (`B`)**, **Eraser (`E`)**, **Magic Fill (`G`)**, and **Pan (`H` or `Space+drag`)**.
* **Finetune Manual Regions (Seeded Auto-Seg):** Use painted strokes as seeds in CIELAB + local texture space to:
* **Expand & Refine (Local Margin or Whole Slide)** into unlabelled tissue matching each group's signature.
* **Boundary Snap** rough borders to true histological edges.


* **Whole-Image Auto-Seg:** Unsupervised K-means++ clustering with configurable **Sensitivity / Groups (K)**, **Color vs Texture**, **Spatial Smoothing**, and **Exclude White Background**.

---

## Local Installation & Running on `localhost`

### 1. Clone and enter the directory

```bash
git clone https://github.com/codedbypartha/PATCH.git
cd patch

```

### 2. Create an isolated Python environment

Using `conda` / `mamba`:

```bash
conda create -n patch python=3.11 -y
conda activate patch

```

Or using `venv`:

```bash
python3 -m venv .venv
source .venv/bin/activate        # Linux / macOS
# .venv\Scripts\activate         # Windows PowerShell

```

### 3. Install dependencies

```bash
pip install -r requirements.txt

```

### 4. Start the server on `localhost`

```bash
uvicorn app:app --host 127.0.0.1 --port 8000 --workers 1

```

Open **`http://localhost:8000`** in your browser.

*(For quick offline testing on small `.jpg`/`.png` images without the backend, you can also open `index.html` directly in your browser.)*

---

## Running on a Headless HPC Node (via SSH Tunnel / MobaXterm)

Because large `.ome.tiff` decoding and server-side segmentation happen on the server while the UI runs in your local browser, **SSH local port forwarding** is recommended over X11 forwarding.

### 1. Set workspace storage and launch `uvicorn`

In your HPC terminal (inside a `tmux`/`screen` session or an interactive compute allocation with enough RAM for your largest slide):

```bash
cd /path/to/patch
export PATCH_WORKSPACE=/scratch/$USER/patch_work
mkdir -p "$PATCH_WORKSPACE"
uvicorn app:app --host 127.0.0.1 --port 8421 --workers 1

```

* If port `8421` (or `8000`) is already in use, pick another free port.
* Keep this terminal running while you work.

### 2. Forward the port from your local machine

Open a **separate** local terminal (PowerShell, Command Prompt, or MobaXterm local tab):

```bash
ssh -N -L 8421:127.0.0.1:8421 <username>@<hpc-login-node>

```

* **MobaXterm GUI alternative:** **Tunneling → New SSH tunnel** → Local port `8421`, Remote server `<hpc-login-node>`, Remote port `8421`.
* **Compute node behind a login node:** Start `uvicorn` with `--host 0.0.0.0 --port <PORT>` on `<compute-node>`, then run:
```bash
ssh -N -L <PORT>:<compute-node>:<PORT> <username>@<hpc-login-node>

```



### 3. Open the UI locally

Navigate to **`http://localhost:8421`** (or your chosen local port) in your desktop browser.

---

## HPC Notes & Caveats

* **Workspace storage (`HISTOSEG_WORKSPACE`):** Point this environment variable to a scratch or project directory with sufficient quota rather than `/tmp`.
* **Session state:** Active sessions are kept in memory (`SESSIONS`), so run a single `uvicorn` worker (`--workers 1`).
* **Multi-dimensional TIFFs:** 4D/5D stacks take the first Z/T slice for 2D segmentation; verify `axes` (`CYX` vs `YXC`) and channel ordering on your exports.

---

## Companion Tool

* **MATCH** (*Manual Affine Transform for Consecutive Histology*) — Interactive 2D affine registration for consecutive tissue sections.

