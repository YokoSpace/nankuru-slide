$ErrorActionPreference = 'Stop'
$root = Join-Path $env:ProgramData 'NankuruPowerPoint'
New-Item -Type Directory -Path $root -Force | Out-Null

foreach ($name in 'setup.ps1', 'worker.ps1', 'pptx_print_pdf.ps1', 'powerpoint.xml', 'worker.token') {
    $source = Join-Path $PSScriptRoot $name
    $target = Join-Path $root $name
    Copy-Item -LiteralPath $source -Destination $target -Force
    if ((Get-FileHash -LiteralPath $source).Hash -ne (Get-FileHash -LiteralPath $target).Hash) {
        throw "OEM copy verification failed: $name"
    }
}
& "$root\setup.ps1"
