param([switch] $AfterUpdate)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$bridge = 'http://192.168.254.1:8765'
$headers = @{ Authorization = 'Bearer ' + (Get-Content -Raw "$root\worker.token").Trim() }
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$setupTask = 'NankuruPowerPointSetup'
$workerTask = 'NankuruPowerPointWorker'
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
$printer = 'Microsoft Print to PDF'
$feature = 'Printing-PrintToPDFServices-Features'
$powerPoint = "$env:ProgramFiles\Microsoft Office\root\Office16\POWERPNT.EXE"
$restart = $false

function Register-DesktopTask([string] $Name, [string] $Script, [string] $Options = '') {
    $level = if ($Name -eq $workerTask) { 'Limited' } else { 'Highest' }
    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel $level
    $arguments = "-NoProfile -NonInteractive -STA -WindowStyle Hidden -ExecutionPolicy RemoteSigned -File `"$Script`" $Options"
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $arguments
    Register-ScheduledTask -TaskName $Name -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
}

function Install-PrintToPdfUpdate {
    $build = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
    if ($build.CurrentBuild -ne '26100' -or $build.UBR -ge 9457) {
        throw 'Microsoft Print to PDF is unavailable. Use a Windows ISO that includes the PDF printer.'
    }
    # DISM discovers the prerequisite checkpoint when both packages share a directory.
    $catalog = 'https://catalog.sf.dl.delivery.mp.microsoft.com/filestreamingservice/files'
    $updateDir = Join-Path $root 'windows-update'
    New-Item -ItemType Directory -Path $updateDir -Force | Out-Null
    $updates = @(
        'd8b7f92b-bd35-4b4c-96e5-46ce984b31e0/public/windows11.0-kb5043080-x64_953449672073f8fb99badb4cc6d5d7849b9c83e8.msu'
        '471c8f54-b9fc-491d-9944-234d5db009f0/public/windows11.0-kb5129195-x64_ed361878ec2b56a7dfdb8f256565263a7fdc8eaa.msu'
    )
    foreach ($update in $updates) {
        $package = Join-Path $updateDir ($update.Split('/')[-1])
        if (-not (Test-Path -LiteralPath $package)) {
            Write-Output "Downloading $(Split-Path -Leaf $package)"
            & curl.exe --fail --location --retry 3 --silent --show-error --output "$package.part" "$catalog/$update"
            if ($LASTEXITCODE -ne 0) { throw "Windows update download failed: $LASTEXITCODE" }
            Move-Item -LiteralPath "$package.part" -Destination $package
        }
    }
    & dism.exe /Online /Add-Package "/PackagePath:$package" /Quiet /NoRestart
    if ($LASTEXITCODE -notin 0, 3010) { throw "DISM could not install KB5129195: $LASTEXITCODE" }
}

Start-Transcript -Path "$root\setup.log" -Append
try {
    $licensing = 'HKLM:\SOFTWARE\Policies\Microsoft\Office\16.0\Common\Licensing'
    New-Item -Path $licensing -Force | Out-Null
    New-ItemProperty -Path $licensing -Name ViewerMode -PropertyType DWord -Value 1 -Force | Out-Null
    $office = 'HKCU:\Software\Microsoft\Office\16.0\Common\General'
    New-Item -Path $office -Force | Out-Null
    New-ItemProperty -Path $office -Name ShownFirstRunOptin -PropertyType DWord -Value 1 -Force | Out-Null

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

    if (-not (Test-Path -LiteralPath $powerPoint)) {
        for ($attempt = 0; ; $attempt++) {
            try {
                Invoke-WebRequest -Headers $headers -UseBasicParsing -TimeoutSec 60 "$bridge/odt.exe" -OutFile "$root\odt.exe"
                break
            } catch {
                if ($attempt -ge 59) { throw }
                Start-Sleep -Seconds 5
            }
        }
        $signature = Get-AuthenticodeSignature "$root\odt.exe"
        if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'CN=Microsoft Corporation,') {
            throw 'Microsoft signature on the Office Deployment Tool could not be verified.'
        }
        $odt = Join-Path $root 'odt'
        New-Item -Type Directory -Path $odt -Force | Out-Null
        $extract = Start-Process "$root\odt.exe" -ArgumentList "/quiet /extract:`"$odt`"" -Wait -PassThru
        if ($extract.ExitCode -ne 0) { throw "ODT extraction failed: $($extract.ExitCode)" }
        $install = Start-Process "$odt\setup.exe" -ArgumentList "/configure `"$root\powerpoint.xml`"" -Wait -PassThru
        if ($install.ExitCode -ne 0) { throw "ODT install failed: $($install.ExitCode)" }
    }
    $officeVersion = (Get-Item -LiteralPath $powerPoint).VersionInfo.ProductVersion
    $expectedVersion = ([xml](Get-Content -LiteralPath "$root\powerpoint.xml" -Raw)).Configuration.Add.Version
    if ([version]$officeVersion -lt [version]$expectedVersion) { throw "PowerPoint version $officeVersion does not match $expectedVersion." }
    Write-Output "PowerPoint: $officeVersion"

    if (-not (Get-Printer -Name $printer -ErrorAction SilentlyContinue)) {
        try {
            $enabled = Enable-WindowsOptionalFeature -Online -FeatureName $feature -All -NoRestart
            if ($enabled.RestartNeeded) {
                Register-DesktopTask $setupTask $PSCommandPath $(if ($AfterUpdate) { '-AfterUpdate' } else { '' })
                $restart = $true
                return
            }
        } catch {
            Write-Warning $_
        }
    }
    if (-not (Get-Printer -Name $printer -ErrorAction SilentlyContinue)) {
        if ($AfterUpdate) { throw 'Microsoft Print to PDF is unavailable after Windows Update.' }
        Install-PrintToPdfUpdate
        Register-DesktopTask $setupTask $PSCommandPath '-AfterUpdate'
        $restart = $true
        return
    }

    $settingsKey = 'HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Windows'
    New-ItemProperty -Path $settingsKey -Name LegacyDefaultPrinterMode -PropertyType DWord -Value 1 -Force | Out-Null
    (New-Object -ComObject WScript.Network).SetDefaultPrinter($printer)
    Register-DesktopTask $workerTask "$root\worker.ps1"
    Start-ScheduledTask -TaskName $workerTask
    Unregister-ScheduledTask -TaskName $setupTask -Confirm:$false -ErrorAction SilentlyContinue
} catch {
    Write-Output ($_ | Out-String)
    throw
} finally {
    Stop-Transcript
    try {
        Invoke-WebRequest -Headers $headers -UseBasicParsing -TimeoutSec 15 "$bridge/setup.log" -Method Put -InFile "$root\setup.log" | Out-Null
    } catch {
        Write-Warning "Could not upload setup.log: $_"
    }
    if ($restart) { Restart-Computer -Force }
}
