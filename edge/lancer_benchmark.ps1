# M4 : lance le benchmark depuis la racine du projet.
param(
    [string]$Source = "dataset/red_light/videos/red_light_01.mp4",
    [string]$Model = "yolo26n_openvino_model"
)

if (-not (Test-Path ".venv\Scripts\Activate.ps1")) {
    Write-Host "Environnement absent. Creer d'abord : python -m venv .venv"
    exit 1
}
. .venv\Scripts\Activate.ps1

if ($Model -like "*openvino*" -and -not (Test-Path $Model)) {
    Write-Host "Export OpenVINO du modele..."
    python -m pip install openvino==2026.5.0
    python -c "from ultralytics import YOLO; YOLO('yolo26n.pt').export(format='openvino')"
}

python -m edge.benchmark_stages --source $Source --model $Model