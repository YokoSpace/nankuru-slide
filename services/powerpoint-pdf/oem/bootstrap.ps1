$ErrorActionPreference = 'Stop'
$root = Join-Path $env:ProgramData 'NankuruPowerPoint'
$bridge = 'http://192.168.254.1:8765'
New-Item -Type Directory -Path $root -Force | Out-Null

# Keep retrying while the VM and bridge initialize independently.
for ($attempt = 0; ; $attempt++) {
    try {
        Invoke-WebRequest -UseBasicParsing -TimeoutSec 10 "$bridge/setup.ps1" -OutFile "$root\setup.ps1"
        break
    } catch {
        if ($attempt -ge 59) { throw }
        Start-Sleep -Seconds 5
    }
}
& "$root\setup.ps1"
