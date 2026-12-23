# Camera-trap image env: reuses torch 2.11+cu128 from the ad-tools venv (read-only via a .pth), installs only small extras.
# Never installs a second torch. Run from the repo root:  powershell -File scripts\setup_image_env.ps1
$ErrorActionPreference = "Stop"
$Base   = if ($env:TORCH_VENV) { $env:TORCH_VENV } else { "$HOME\.local\share\ad-tools" }  # owns torch; do NOT pip install into it
$Venv   = Join-Path (Split-Path $PSScriptRoot -Parent) ".venv-img"
$Py     = Join-Path $Venv "Scripts\python.exe"
$env:PIP_DISABLE_PIP_VERSION_CHECK = "1"

if (-not (Test-Path $Py)) { & "$Base\Scripts\python.exe" -m venv $Venv }
# --system-site-packages does not see a venv-as-base, so expose its site-packages with a .pth (appended = lower priority)
Set-Content -Path (Join-Path $Venv "Lib\site-packages\_adtools.pth") -Value "$Base\Lib\site-packages"

# open_clip_torch 4.x wants torch>=2.12 (would download torch 2.16) -> pin <4.
# torchvision must be the cu128 build matching torch 2.11 (PyPI's Windows wheel is CPU-only and breaks CUDA nms).
$pkgs = @("open_clip_torch<4", "torchvision==0.26.0", "pyarrow", "megadetector")
& $Py -m pip install --dry-run @pkgs --extra-index-url https://download.pytorch.org/whl/cu128 | Select-String "Would install"
if (& $Py -m pip install --dry-run @pkgs --extra-index-url https://download.pytorch.org/whl/cu128 | Select-String "Would install.* torch-") {
    throw "pip would download a new torch - aborting, pin around it"
}
& $Py -m pip install @pkgs --extra-index-url https://download.pytorch.org/whl/cu128
& $Py -c "import torch,torchvision,open_clip;print(torch.__version__,torchvision.__version__,open_clip.__version__,torch.cuda.is_available())"

# Weights (downloaded on first run, cached):
#   MegaDetector MDV1000-REDWOOD (~281 MB) -> %TEMP%\megadetector_models
#   BioCLIP 2 open_clip_model.safetensors (~1.7 GB) -> $env:HF_HOME (hub cache); pre-fetch only the safetensors:
& $Py -c "from huggingface_hub import snapshot_download as s; print(s('imageomics/bioclip-2', allow_patterns=['open_clip_model.safetensors','*.json','merges.txt']))"
