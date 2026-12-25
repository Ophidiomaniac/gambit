param([Parameter(Mandatory = $true)][string]$Assets)
$ErrorActionPreference = "Stop"
$directory = Join-Path $Assets "Models\Maia3"
New-Item -ItemType Directory -Force -Path $directory | Out-Null
$destination = Join-Path $directory "maia3-5m.pt"
if (Test-Path -LiteralPath $destination) { Write-Host "Checkpoint already exists: $destination"; exit 0 }
$temporary = "$destination.partial"
try {
    Invoke-WebRequest -Uri "https://huggingface.co/UofTCSSLab/Maia3-5M/resolve/b6559de2398d7140b985f28fd2c19fb5e47ddabe/maia3-5m.pt" -OutFile $temporary
    $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $temporary).Hash.ToLowerInvariant()
    if ($hash -ne "ba14208b2992d85502f5fb501934abf6aaaeb355e9f3fdf90e326911f562524f") { throw "Maia checkpoint checksum mismatch" }
    Move-Item -LiteralPath $temporary -Destination $destination
    Write-Host "Saved checkpoint to $destination"
} finally {
    if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary }
}
