$ErrorActionPreference = 'Stop'
$bridge = 'http://192.168.254.1:8765'
$script = Join-Path $PSScriptRoot 'pptx_print_pdf.ps1'
$workerLog = Join-Path $PSScriptRoot 'worker.log'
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
        $response = Invoke-WebRequest -UseBasicParsing -TimeoutSec 10 "$bridge/job"
        if ($response.StatusCode -eq 204) { continue }
        $id = $response.Content.Trim()
        if ($id -eq $completed) { continue }
        if ($id -cnotmatch '^[0-9a-f]{32}$') { throw 'Invalid job ID from the Linux host.' }
        $url = "$bridge/jobs/$id"
        $jobDir = Join-Path ([IO.Path]::GetTempPath()) ("nankuru-job-" + [Guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Path $jobDir | Out-Null
        $inputPptx = Join-Path $jobDir 'input.pptx'
        $outputPdf = Join-Path $jobDir 'printed.pdf'
        $errors = Join-Path $jobDir 'error.txt'
        Invoke-WebRequest -UseBasicParsing -TimeoutSec 60 "$url/input.pptx" -OutFile $inputPptx
        $options = "-NoProfile -NonInteractive -STA -ExecutionPolicy RemoteSigned -File `"$script`" -InputPptx `"$inputPptx`" -OutputPdf `"$outputPdf`""
        $started = Get-Date
        $session = [Diagnostics.Process]::GetCurrentProcess().SessionId
        $process = Start-Process powershell.exe -ArgumentList $options -WindowStyle Hidden -RedirectStandardError $errors -PassThru
        # Keep the process handle open so Windows PowerShell can read ExitCode after it exits.
        [void] $process.Handle
        if (-not $process.WaitForExit(180000)) {
            $process.Kill()
            $process.WaitForExit()
            Get-Process -Name POWERPNT -ErrorAction SilentlyContinue |
                Where-Object { $_.SessionId -eq $session -and $_.StartTime -ge $started } |
                Stop-Process -Force -ErrorAction SilentlyContinue
            [IO.File]::WriteAllText($errors, 'PowerPoint print timed out after 180 seconds.')
        }
        $printed = Get-Item -LiteralPath $outputPdf -ErrorAction SilentlyContinue
        if ($printed.Length -gt 256MB) {
            [IO.File]::WriteAllText($errors, 'The printed PDF exceeds 256 MiB.')
            $printed = $null
        }
        if ($process.ExitCode -ne 0 -or -not $printed) {
            if ((Get-Item -LiteralPath $errors).Length -eq 0) {
                [IO.File]::WriteAllText($errors, "PowerPoint print failed with exit code $($process.ExitCode).")
            }
            Invoke-WebRequest -UseBasicParsing -TimeoutSec 30 "$url/error.txt" -Method Put -InFile $errors | Out-Null
        } else {
            Invoke-WebRequest -UseBasicParsing -TimeoutSec 60 "$url/printed.pdf" -Method Put -InFile $outputPdf | Out-Null
        }
        $completed = $id
    } catch {
        Set-Content -LiteralPath $workerLog -Value "$(Get-Date -Format o) $($_.Exception.Message)" -Encoding UTF8
    } finally {
        if ($jobDir) { Remove-Item -LiteralPath $jobDir -Recurse -Force -ErrorAction SilentlyContinue }
        Start-Sleep -Seconds 2
    }
}
