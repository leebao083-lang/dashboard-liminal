# Run once in PowerShell to make the tray app start at Windows sign-in.
$ErrorActionPreference = 'Stop'
$projectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$pythonExe = Join-Path (Split-Path -Parent (Get-Command python.exe -ErrorAction Stop).Source) 'pythonw.exe'
$mainPy = Join-Path $projectDir 'main.py'
$watchdogPy = Join-Path $projectDir 'rainmeter_watchdog.py'
$taskName = 'RainmeterDashboardTray'
$watchdogTaskName = 'RainmeterDashboardWatchdog'

if (-not (Test-Path -LiteralPath $pythonExe)) {
    throw "pythonw.exe was not found beside Python. Install Python with the Windows launcher, then try again."
}

$action = New-ScheduledTaskAction -Execute $pythonExe -Argument ('"{0}"' -f $mainPy) -WorkingDirectory $projectDir
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
$watchdogAction = New-ScheduledTaskAction -Execute $pythonExe -Argument ('"{0}"' -f $watchdogPy) -WorkingDirectory $projectDir
Register-ScheduledTask -TaskName $watchdogTaskName -Action $watchdogAction -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
Write-Host "Created '$taskName' and '$watchdogTaskName'."
