$ErrorActionPreference = 'Stop'
$bridge = 'http://192.168.254.1:8765'
$script = Join-Path $PSScriptRoot 'pptx_print_pdf.ps1'
$workerLog = Join-Path $env:LOCALAPPDATA 'NankuruPowerPoint-worker.log'
$headers = @{ Authorization = 'Bearer ' + (Get-Content -Raw "$PSScriptRoot\worker.token").Trim() }

function Stop-OwnedPowerPoint([string] $OwnerFile) {
    if (-not (Test-Path -LiteralPath $OwnerFile)) { return }
    $identity = [IO.File]::ReadAllText($OwnerFile).Split(' ')
    $owned = Get-Process -Id ([int]$identity[0]) -ErrorAction SilentlyContinue
    if ($owned -and $owned.ProcessName -eq 'POWERPNT' -and
        $owned.SessionId -eq [Diagnostics.Process]::GetCurrentProcess().SessionId -and
        $owned.StartTime.ToUniversalTime().Ticks -eq [long]$identity[1]) {
        $owned.Kill()
        [void] $owned.WaitForExit(5000)
    }
}

$completed = ''

# The Office first-run privacy dialog blocks PowerPoint COM calls.
$telemetry = 'HKCU:\Software\Policies\Microsoft\Office\Common\ClientTelemetry'
if (-not (Test-Path -LiteralPath $telemetry)) {
    New-Item -Path $telemetry -Force | Out-Null
}
New-ItemProperty -Path $telemetry -Name SendTelemetry -PropertyType DWord -Value 3 -Force | Out-Null
$privacy = 'HKCU:\Software\Microsoft\Office\16.0\Common\Privacy\SettingsStore\Anonymous'
if (-not (Test-Path -LiteralPath $privacy)) {
    New-Item -Path $privacy -Force | Out-Null
}
foreach ($notice in 'RequiredDiagnosticDataNoticeVersion', 'OptionalDiagnosticDataConsentVersion', 'ConnectedExperiencesNoticeVersion') {
    New-ItemProperty -Path $privacy -Name $notice -PropertyType DWord -Value 1 -Force | Out-Null
}

while ($true) {
    $jobDir = $null
    try {
        $response = Invoke-WebRequest -UseBasicParsing -TimeoutSec 10 -Headers $headers "$bridge/job"
        if ($response.StatusCode -eq 204) { continue }
        $id, $token = $response.Content.Trim().Split(' ')
        if ($token -cnotmatch '^[0-9a-f]{64}$') { throw 'Invalid job token.' }
        $jobHeaders = @{ Authorization = "Bearer $token" }
        if ($id -eq $completed) { continue }
        if ($id -cnotmatch '^[0-9a-f]{32}$') { throw 'Invalid job ID from the Linux host.' }
        $url = "$bridge/jobs/$id"
        $jobDir = Join-Path ([IO.Path]::GetTempPath()) ("nankuru-job-" + [Guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Path $jobDir | Out-Null
        $inputPptx = Join-Path $jobDir 'input.pptx'
        $outputPdf = Join-Path $jobDir 'printed.pdf'
        $errors = Join-Path $jobDir 'error.txt'
        Invoke-WebRequest -UseBasicParsing -TimeoutSec 60 -Headers $jobHeaders "$url/input.pptx" -OutFile $inputPptx
        Invoke-WebRequest -UseBasicParsing -TimeoutSec 5 -Headers $jobHeaders "$url/active" | Out-Null
        $owner = Join-Path $jobDir 'owner.txt'
        $options = "-NoProfile -NonInteractive -STA -ExecutionPolicy RemoteSigned -File `"$script`" -InputPptx `"$inputPptx`" -OutputPdf `"$outputPdf`" -OwnerFile `"$owner`""
        $timer = [Diagnostics.Stopwatch]::StartNew()
        $process = Start-Process powershell.exe -ArgumentList $options -WindowStyle Hidden -RedirectStandardError $errors -PassThru
        # Keep the process handle open so Windows PowerShell can read ExitCode after it exits.
        [void] $process.Handle
        try {
            while (-not $process.WaitForExit(2000)) {
                if ($timer.Elapsed.TotalSeconds -ge 180) { break }
                # The host removes current on timeout or cancellation. Fail closed on lost contact.
                Invoke-WebRequest -UseBasicParsing -TimeoutSec 5 -Headers $jobHeaders "$url/active" | Out-Null
            }
        } finally {
            if (-not $process.HasExited) {
                $process.Kill()
                [void] $process.WaitForExit(5000)
                [IO.File]::WriteAllText($errors, 'PowerPoint print timed out after 180 seconds.')
            }
            if (-not $process.HasExited -or $process.ExitCode -ne 0) { Stop-OwnedPowerPoint $owner }
        }
        $printed = Get-Item -LiteralPath $outputPdf -ErrorAction SilentlyContinue
        if ($printed.Length -gt 256MB) {
            [IO.File]::WriteAllText($errors, 'The printed PDF exceeds 256 MiB.')
            $printed = $null
        }
        if ($process.ExitCode -ne 0 -or -not $printed) {
            $errorSize = (Get-Item -LiteralPath $errors).Length
            if ($errorSize -eq 0 -or $errorSize -gt 64KB) {
                [IO.File]::WriteAllText($errors, "PowerPoint print failed with exit code $($process.ExitCode).")
            }
            Invoke-WebRequest -UseBasicParsing -TimeoutSec 30 -Headers $jobHeaders "$url/error.txt" -Method Put -InFile $errors | Out-Null
        } else {
            Invoke-WebRequest -UseBasicParsing -TimeoutSec 60 -Headers $jobHeaders "$url/printed.pdf" -Method Put -InFile $outputPdf | Out-Null
        }
        $completed = $id
    } catch {
        $failure = $_.Exception.Message
        if ((Get-Item -LiteralPath $workerLog -ErrorAction SilentlyContinue).Length -ge 1MB) {
            Move-Item -LiteralPath $workerLog -Destination "$workerLog.1" -Force -ErrorAction SilentlyContinue
        }
        Add-Content -LiteralPath $workerLog -Value "$(Get-Date -Format o) $failure" -Encoding UTF8 -ErrorAction SilentlyContinue
    } finally {
        if ($jobDir) { Remove-Item -LiteralPath $jobDir -Recurse -Force -ErrorAction SilentlyContinue }
        Start-Sleep -Seconds 2
    }
}
