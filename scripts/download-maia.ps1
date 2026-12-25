param([string]$Assets = "D:\GambitDB")
$ErrorActionPreference = "Stop"
$directory = Join-Path $Assets "Models\Maia3"
New-Item -ItemType Directory -Force -Path $directory | Out-Null
$destination = Join-Path $directory "maia3-5m.pt"
if (Test-Path -LiteralPath $destination) { Write-Host "Checkpoint already exists: $destination"; exit 0 }
$temporary = "$destination.partial"
try {
    Invoke-WebRequest -Uri "https://huggingface.co/UofTCSSLab/Maia3-5M/resolve/main/maia3-5m.pt" -OutFile $temporary
    Move-Item -LiteralPath $temporary -Destination $destination
    Write-Host "Saved checkpoint to $destination"
} finally {
    if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary }
}
