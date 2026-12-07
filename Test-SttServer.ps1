$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $here

$python = $null
foreach ($candidate in @('py', 'python')) {
    $command = Get-Command $candidate -ErrorAction SilentlyContinue
    if ($command) { $python = $command.Source; break }
}
if (-not $python) { throw 'Python tidak ditemukan.' }
# resolve the real interpreter (py.exe is only a launcher)
$pythonExe = (& $python -c "import sys; print(sys.executable)").Trim()
if (-not $pythonExe) { $pythonExe = $python }

Write-Host 'Cek sintaks stt_server.py ...'
& $pythonExe -m py_compile stt_server.py
if ($LASTEXITCODE -ne 0) { throw 'stt_server.py gagal dikompilasi.' }

# port bebas
$listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 0)
$listener.Start()
$port = ([System.Net.IPEndPoint]$listener.LocalEndpoint).Port
$listener.Stop()

$oldPort = $env:PORT
$oldBin = $env:WHISPER_BIN
$oldModel = $env:WHISPER_MODEL
$env:PORT = "$port"
$env:WHISPER_BIN = ''
$env:WHISPER_MODEL = ''

$base = "http://127.0.0.1:$port"
$proc = Start-Process -FilePath $pythonExe -ArgumentList @('stt_server.py') -PassThru -WindowStyle Hidden

$script:Pass = 0
$script:Fail = 0
function Test-Item {
    param([string]$Name, [scriptblock]$Block)
    try {
        & $Block
        Write-Host "  PASS  $Name" -ForegroundColor Green
        $script:Pass++
    } catch {
        Write-Host "  FAIL  $Name" -ForegroundColor Red
        Write-Host "        $($_.Exception.Message)" -ForegroundColor Red
        $script:Fail++
    }
}

function Get-StatusCode {
    param([scriptblock]$Block)
    try { $r = & $Block; return [int]$r.StatusCode } catch {
        $resp = $_.Exception.Response
        if ($resp) { return [int]$resp.StatusCode }
        throw
    }
}

try {
    Write-Host ''
    Write-Host '  STT Server - Self Test' -ForegroundColor Cyan
    Write-Host '  ----------------------' -ForegroundColor Cyan
    Write-Host ''

    $ready = $false
    for ($i = 0; $i -lt 40; $i++) {
        try { Invoke-WebRequest "$base/api/info" -UseBasicParsing -TimeoutSec 2 | Out-Null; $ready = $true; break } catch { Start-Sleep -Milliseconds 250 }
    }
    if (-not $ready) { throw "Server tidak merespons di port $port." }

    Test-Item 'GET /api/info reports status' {
        $info = Invoke-RestMethod "$base/api/info"
        if (-not $info.ok) { throw 'ok bukan true' }
        if ($info.lang -ne 'id') { throw "lang tidak wajar: $($info.lang)" }
        if ($info.whisper -ne '') { throw "whisper seharusnya kosong: $($info.whisper)" }
    }

    Test-Item 'halaman utama tersedia' {
        $r = Invoke-WebRequest "$base/" -UseBasicParsing
        if ($r.StatusCode -ne 200) { throw "status $($r.StatusCode)" }
        if ($r.Content -notmatch 'STT') { throw "index.html tidak berisi 'STT'." }
    }

    Test-Item 'aset statis tersedia' {
        $r = Invoke-WebRequest "$base/style.css" -UseBasicParsing
        if ($r.StatusCode -ne 200) { throw "status $($r.StatusCode)" }
        if ($r.Headers['Content-Type'] -notmatch 'text/css') { throw "MIME salah: $($r.Headers['Content-Type'])" }
    }

    Test-Item 'CORS preflight dijawab 204' {
        $code = Get-StatusCode { Invoke-WebRequest "$base/api/info" -Method Options -UseBasicParsing }
        if ($code -ne 204) { throw "status $code" }
    }

    Test-Item 'body kosong ditolak (400)' {
        $code = Get-StatusCode { Invoke-WebRequest "$base/api/transcribe" -Method Post -Body '' -ContentType 'audio/wav' -UseBasicParsing }
        if ($code -ne 400) { throw "status $code" }
    }

    Test-Item 'audio tanpa whisper gagal dengan pesan jelas (500)' {
        $bytes = [byte[]](1..64)
        try {
            Invoke-RestMethod "$base/api/transcribe" -Method Post -Body $bytes -ContentType 'audio/wav'
            throw 'seharusnya gagal karena whisper belum diatur'
        } catch {
            $resp = $_.Exception.Response
            if (-not $resp -or [int]$resp.StatusCode -ne 500) { throw }
            $text = "$($_.ErrorDetails.Message)"
            if (-not $text) {
                $reader = New-Object System.IO.StreamReader($resp.GetResponseStream())
                $text = $reader.ReadToEnd()
            }
            if ($text -notmatch 'whisper') { throw "pesan tidak jelas: $text" }
        }
    }

    Test-Item 'file tidak ada dijawab 404' {
        $code = Get-StatusCode { Invoke-WebRequest "$base/tidak-ada.txt" -UseBasicParsing }
        if ($code -ne 404) { throw "status $code" }
    }
} finally {
    Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
    $env:PORT = $oldPort
    $env:WHISPER_BIN = $oldBin
    $env:WHISPER_MODEL = $oldModel
    Write-Host ''
    Write-Host "  Hasil: $($script:Pass) lulus, $($script:Fail) gagal" -ForegroundColor $(if ($script:Fail -eq 0) { 'Green' } else { 'Red' })
    Write-Host ''
}

if ($script:Fail -gt 0) { exit 1 }
