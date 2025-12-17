param(
    [string]$ScriptPath = "webapp.py",
    [ValidateSet('Job','Detached')]
    [string]$Mode = 'Detached',
    [string]$Python = 'python',
    [switch]$UsePythonW,
    [string]$LogDir = '.\logs',
    [switch]$NoNewWindow
)

if (-not (Test-Path $ScriptPath)) {
    Write-Error "Script path '$ScriptPath' not found. Run this script from your project root or give an absolute path."
    exit 1
}

if (-not (Test-Path $LogDir)) { New-Item -ItemType Directory -Path $LogDir | Out-Null }
$stdout = Join-Path $LogDir 'bg_stdout.log'
$stderr = Join-Path $LogDir 'bg_stderr.log'

if ($Mode -eq 'Job') {
    Write-Output "Starting PowerShell job for $ScriptPath"
    # Pass the python executable and script path as separate arguments so PowerShell
    # can call them with the call operator (&) correctly inside the job.
    Start-Job -ScriptBlock { param($python, $script) & $python $script } -ArgumentList $Python, $ScriptPath -Name "BackgroundPython_$([System.Guid]::NewGuid())" | Out-Null
    Write-Output "Job started. Use Get-Job to inspect and Receive-Job to get output. Use Receive-Job -Keep to keep output for later."
    return
}

$exe = if ($UsePythonW) { 'pythonw' } else { $Python }
$arg = $ScriptPath

$startArgs = @{
    FilePath = $exe
    ArgumentList = $arg
    WorkingDirectory = (Get-Location).Path
    WindowStyle = 'Hidden'
}

$proc = Start-Process @startArgs -PassThru
if ($proc) {
    $pidFile = Join-Path $LogDir 'bg.pid'
    "$($proc.Id)" | Out-File -FilePath $pidFile -Encoding ascii
    Write-Output "Started process PID=$($proc.Id). PID written to $pidFile"
} else {
    Write-Error "Failed to start process."
}

Write-Output "Useful commands:"
Write-Output "  Get-Process -Id <pid>"
Write-Output "  Stop-Process -Id <pid>"
Write-Output "  Get-Job | Stop-Job"