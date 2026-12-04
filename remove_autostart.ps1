# Removes the Windows log-in task created by install_autostart.ps1.
$taskName = 'RainmeterDashboardTray'
Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction Stop
Write-Host "Removed '$taskName'."
$watchdogTaskName = 'RainmeterDashboardWatchdog'
Unregister-ScheduledTask -TaskName $watchdogTaskName -Confirm:$false -ErrorAction SilentlyContinue
Write-Host "Removed '$watchdogTaskName'."
