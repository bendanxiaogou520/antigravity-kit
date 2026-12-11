param(
    [ValidateSet("en", "zh")]
    [string]$Lang = "en",
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"

$repoDir = $PSScriptRoot
$geminiDir = Join-Path $env:USERPROFILE ".gemini"
$configDir = Join-Path $geminiDir "config"
$hooksDir = Join-Path $configDir "hooks"
$hooksJsonPath = Join-Path $configDir "hooks.json"

function Resolve-RealPython {
    $candidates = @()
    $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        try {
            $resolved = & py -3 -c "import sys; print(sys.executable)" 2>$null
            if ($resolved -and (Test-Path $resolved.Trim())) {
                return $resolved.Trim()
            }
        } catch {}
    }
    foreach ($cmdName in @("python", "python3")) {
        $cmd = Get-Command $cmdName -ErrorAction SilentlyContinue
        if ($cmd -and $cmd.Source -and ($cmd.Source -notmatch "WindowsApps")) {
            return $cmd.Source
        }
    }
    $localPy = Join-Path $env:LOCALAPPDATA "Programs\Python"
    if (Test-Path $localPy) {
        $found = Get-ChildItem $localPy -Filter "python.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($found) { return $found.FullName }
    }
    throw "Real Python 3 executable not found (skipping Microsoft Store WindowsApps stub). Please install Python 3.10+."
}

if ($Uninstall) {
    if (Test-Path $hooksJsonPath) {
        $raw = [System.IO.File]::ReadAllText($hooksJsonPath)
        $obj = $raw | ConvertFrom-Json
        $map = @{}
        foreach ($p in $obj.PSObject.Properties) {
            if ($p.Name -ne "memory-guard" -and $p.Name -ne "sound-notify") {
                $map[$p.Name] = $p.Value
            }
        }
        $json = ($map | ConvertTo-Json -Depth 10)
        if (-not $json) { $json = "{}" }
        [System.IO.File]::WriteAllText($hooksJsonPath, $json + "`n", [System.Text.UTF8Encoding]::new($false))
    }
    foreach ($f in @("memory_guard.py", "sound_notify.py")) {
        $target = Join-Path $hooksDir $f
        if (Test-Path $target) { Remove-Item -Force $target }
    }
    Write-Output "Uninstalled memory-guard and sound-notify from $hooksDir"
    exit 0
}

$pythonExe = (Resolve-RealPython) -replace "\\", "/"
New-Item -ItemType Directory -Force -Path $hooksDir | Out-Null

Copy-Item -Force (Join-Path $repoDir "hooks\memory_guard.py") (Join-Path $hooksDir "memory_guard.py")
Copy-Item -Force (Join-Path $repoDir "hooks\sound_notify.py") (Join-Path $hooksDir "sound_notify.py")

$mgPath = (Join-Path $hooksDir "memory_guard.py") -replace "\\", "/"
$snPath = (Join-Path $hooksDir "sound_notify.py") -replace "\\", "/"

$merged = @{}
if (Test-Path $hooksJsonPath) {
    $existingRaw = [System.IO.File]::ReadAllText($hooksJsonPath)
    if (-not [string]::IsNullOrWhiteSpace($existingRaw)) {
        $existingObj = $existingRaw | ConvertFrom-Json
        foreach ($prop in $existingObj.PSObject.Properties) {
            $merged[$prop.Name] = $prop.Value
        }
    }
}

$merged["memory-guard"] = @{
    enabled = $true
    SessionStart = @(
        @{
            type = "command"
            command = if ($Lang -eq "zh") {
                "cmd /c `"set AGY_LANG=zh&& `"$pythonExe`" -X utf8 `"$mgPath`" --event session_start`""
            } else {
                "`"$pythonExe`" -X utf8 `"$mgPath`" --event session_start"
            }
            timeout = 10
        }
    )
    Stop = @(
        @{
            type = "command"
            command = if ($Lang -eq "zh") {
                "cmd /c `"set AGY_LANG=zh&& `"$pythonExe`" -X utf8 `"$mgPath`" --event stop`""
            } else {
                "`"$pythonExe`" -X utf8 `"$mgPath`" --event stop"
            }
            timeout = 10
        }
    )
}

$merged["sound-notify"] = @{
    enabled = $true
    PreToolUse = @(
        @{
            matcher = ".*ask.*question.*"
            hooks = @(
                @{
                    type = "command"
                    command = "`"$pythonExe`" -X utf8 `"$snPath`" --event ask"
                    timeout = 5
                }
            )
        }
    )
    Stop = @(
        @{
            type = "command"
            command = "`"$pythonExe`" -X utf8 `"$snPath`" --event stop"
            timeout = 5
        }
    )
}

$outJson = $merged | ConvertTo-Json -Depth 10
[System.IO.File]::WriteAllText($hooksJsonPath, $outJson + "`n", [System.Text.UTF8Encoding]::new($false))
Write-Output "Installed antigravity-kit hooks using $pythonExe (Lang=$Lang)"
Write-Output "Updated $hooksJsonPath"
