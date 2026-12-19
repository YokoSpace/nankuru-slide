[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string] $InputPptx,
    [Parameter(Mandatory = $true)]
    [string] $OutputPdf,
    [string] $OwnerFile
)

$ErrorActionPreference = 'Stop'

function Wait-PrintedPdf([string] $Path) {
    $deadline = [DateTime]::UtcNow.AddSeconds(120)
    do {
        try {
            # The spooler may create the file before it has finished writing.
            $stream = [IO.File]::Open($Path, 'Open', 'Read', 'Read')
            try {
                if ($stream.Length -ge 8) {
                    $header = [byte[]]::new(5)
                    [void] $stream.Read($header, 0, $header.Length)
                    $tail = [byte[]]::new([Math]::Min(1024, $stream.Length))
                    [void] $stream.Seek(-$tail.Length, 'End')
                    [void] $stream.Read($tail, 0, $tail.Length)
                    if ([Text.Encoding]::ASCII.GetString($header) -eq '%PDF-' -and
                        [Text.Encoding]::ASCII.GetString($tail).TrimEnd().EndsWith('%%EOF')) {
                        return
                    }
                }
            } finally {
                $stream.Dispose()
            }
        } catch [IO.IOException] {
            # The file does not exist yet or the spooler still has it open.
        }
        Start-Sleep -Milliseconds 250
    } while ([DateTime]::UtcNow -lt $deadline)
    throw 'Microsoft Print to PDF did not finish writing a PDF within 120 seconds.'
}

function Assert-OpenablePptx([string] $Path) {
    $stream = [IO.File]::OpenRead($Path)
    try {
        # Password-encrypted OOXML uses a compound file wrapper around the ZIP package.
        $header = [byte[]]::new(8)
        [void] $stream.Read($header, 0, $header.Length)
        if ([BitConverter]::ToString($header) -eq 'D0-CF-11-E0-A1-B1-1A-E1') {
            throw 'Input must be an unencrypted .pptx file.'
        }
    } finally {
        $stream.Dispose()
    }
}

function Set-PrintHiddenSlidesInCopy([string] $Path) {
    # Viewer Mode rejects writes to PrintOptions.PrintHiddenSlides (0x80048240).
    # PrintOut includes hidden slides by default unless the deck has saved print options.
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $zip = [IO.Compression.ZipFile]::Open($Path, 'Update')
    try {
        $entry = $zip.GetEntry('ppt/presProps.xml')
        if (-not $entry) { return }
        # Update mode buffers the entire entry when opening it.
        if ($entry.Length -gt 4MB) { throw 'ppt/presProps.xml exceeds 4 MiB.' }
        $settings = [Xml.XmlReaderSettings]::new()
        $settings.MaxCharactersInDocument = 4MB
        $settings.DtdProcessing = 'Prohibit'
        $stream = $entry.Open()
        try {
            $xml = [Xml.XmlDocument]::new()
            $xml.PreserveWhitespace = $true
            $xml.XmlResolver = $null
            $reader = [Xml.XmlReader]::Create($stream, $settings)
            try { $xml.Load($reader) } finally { $reader.Dispose() }
            $root = $xml.DocumentElement
            $print = $root['prnPr', $root.NamespaceURI]
            if ($print -and $print.GetAttribute('hiddenSlides') -notin '1', 'true') {
                $print.SetAttribute('hiddenSlides', '1')
                $stream.SetLength(0)
                $stream.Position = 0
                $xml.Save($stream)
            }
        } finally {
            $stream.Dispose()
        }
    } finally {
        $zip.Dispose()
    }
}

$sessionId = [Diagnostics.Process]::GetCurrentProcess().SessionId
if ($sessionId -eq 0) {
    throw 'Run the converter in a logged-in Windows desktop session.'
}

$sourceDeck = Get-Item -LiteralPath $InputPptx
if ($sourceDeck -isnot [IO.FileInfo] -or $sourceDeck.Extension -ne '.pptx') {
    throw 'Input must be a .pptx file.'
}
$output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputPdf)
$outputDir = [IO.Path]::GetDirectoryName($output)
if ([IO.Path]::GetExtension($output) -ne '.pdf' -or -not [IO.Directory]::Exists($outputDir)) {
    throw 'Output must be a .pdf path in an existing directory.'
}
if (Test-Path -LiteralPath $output) {
    throw "Output already exists: $output"
}

$printer = 'Microsoft Print to PDF'
$defaultPrinter = Get-CimInstance Win32_Printer -Filter 'Default = TRUE'
if ($defaultPrinter.Name -ne $printer -or $defaultPrinter.DriverName -ne $printer) {
    throw "Set '$printer' as the default printer for the Windows user running the converter."
}

$jobId = [Guid]::NewGuid().ToString('N')
$workDir = Join-Path $outputDir "nankuru-$jobId"
$stagedPdf = Join-Path $outputDir ".nankuru-$jobId.tmp"
$powerPoint = $null
$process = $null
$presentation = $null
$mutex = [Threading.Mutex]::new($false, 'Local\nankuru-powerpoint-pdf')
$ownsLock = $false
try {
    try {
        $ownsLock = $mutex.WaitOne(0)
    } catch [Threading.AbandonedMutexException] {
        $ownsLock = $true
    }
    if (-not $ownsLock) {
        throw 'Another PowerPoint PDF conversion is running in this Windows session.'
    }
    if (Get-Process -Name POWERPNT -ErrorAction SilentlyContinue | Where-Object SessionId -eq $sessionId) {
        throw 'Use a dedicated Windows desktop session with PowerPoint closed before converting.'
    }
    New-Item -ItemType Directory -Path $workDir | Out-Null
    $deckCopy = Join-Path $workDir $sourceDeck.Name
    $printedPdf = Join-Path $workDir 'printed.pdf'
    Copy-Item -LiteralPath $sourceDeck.FullName -Destination $deckCopy
    Assert-OpenablePptx $deckCopy
    Set-PrintHiddenSlidesInCopy $deckCopy
    $launchTime = Get-Date
    $conversionFailed = $false
    $powerPoint = New-Object -ComObject PowerPoint.Application
    try {
        $instances = @(Get-Process -Name POWERPNT | Where-Object SessionId -eq $sessionId)
        if ($instances.Count -ne 1 -or $instances[0].StartTime -lt $launchTime) {
            throw 'Could not identify the PowerPoint process started for this conversion.'
        }
        $process = $instances[0]
        if ($OwnerFile) {
            [IO.File]::WriteAllText("$OwnerFile.tmp", "$($process.Id) $($process.StartTime.ToUniversalTime().Ticks)")
            [IO.File]::Move("$OwnerFile.tmp", $OwnerFile)
        }
        $powerPoint.AutomationSecurity = 3  # msoAutomationSecurityForceDisable
        # msoTrue, msoFalse, msoTrue: read-only, named, with a window.
        $presentation = $powerPoint.Presentations.Open($deckCopy, -1, 0, -1)
        if ($presentation.PrintOptions.ActivePrinter -ne $printer) {
            throw "PowerPoint selected a different printer. Select '$printer' in the Windows guest."
        }
        if ($presentation.PrintOptions.OutputType -ne 1) {
            throw 'Save this presentation with the Full Page Slides print layout before converting.'
        }
        $presentation.PrintOut(1, $presentation.Slides.Count, $printedPdf, 1, -1)
        Wait-PrintedPdf $printedPdf
    } catch {
        $conversionFailed = $true
        [Console]::Error.WriteLine("PowerPoint conversion failed at $($_.InvocationInfo.Line.Trim())")
        throw
    } finally {
        try {
            if ($null -ne $presentation) {
                $presentation.Close()
                [void] [Runtime.InteropServices.Marshal]::FinalReleaseComObject($presentation)
            }
            $closeProcess = $null -ne $process -and $powerPoint.Presentations.Count -eq 0
            [void] [Runtime.InteropServices.Marshal]::FinalReleaseComObject($powerPoint)
            if ($closeProcess -and -not $process.HasExited) {
                # Viewer Mode denies Application.Quit and may leave the process running.
                [void] $process.CloseMainWindow()
                if (-not $process.WaitForExit(2000)) {
                    $process.Kill()
                    if (-not $process.WaitForExit(5000)) {
                        throw 'The PowerPoint process started for this conversion did not exit.'
                    }
                }
            }
        } catch {
            [Console]::Error.WriteLine("PowerPoint cleanup failed at $($_.InvocationInfo.Line.Trim()) $($_.Exception.Message)")
            if (-not $conversionFailed) { throw }
        }
    }
    # Publish on the destination volume only after the spooler closes the PDF.
    [IO.File]::Copy($printedPdf, $stagedPdf)
    [IO.File]::Move($stagedPdf, $output)
    Write-Output $output
} finally {
    Remove-Item -LiteralPath $stagedPdf, $workDir -Recurse -Force -ErrorAction SilentlyContinue
    if ($ownsLock) {
        $mutex.ReleaseMutex()
    }
    $mutex.Dispose()
}
