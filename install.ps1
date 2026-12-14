# Run from PowerShell. Registers a logon task (a true Windows service runs in
# session 0 and cannot see or move desktop windows, so a logon task is the correct "service").
# Example: .\install.ps1 -Process app.exe -Monitor '\\.\DISPLAY2'
param(
    [string]$Process,
    [string]$TitleContains,
    [string]$TitleRegex,
    [string]$ClassName,
    [string]$Monitor,
    [int]$MonitorIndex = -1,
    [string]$TaskName = "ScreenPin"
)
$python = (Get-Command pythonw.exe -ErrorAction Stop).Source
$script = Join-Path $PSScriptRoot "screen_pin.py"
$argList = "`"$script`""
if ($Process)       { $argList += " --process `"$Process`"" }
if ($TitleContains) { $argList += " --title-contains `"$TitleContains`"" }
if ($TitleRegex)    { $argList += " --title-regex `"$TitleRegex`"" }
if ($ClassName)     { $argList += " --class-name `"$ClassName`"" }
if ($Monitor)       { $argList += " --monitor `"$Monitor`"" }
if ($MonitorIndex -ge 0) { $argList += " --monitor-index $MonitorIndex" }

$action    = New-ScheduledTaskAction -Execute $python -Argument $argList
$trigger   = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings  = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings -Force
Start-ScheduledTask -TaskName $TaskName
Write-Host "Installed and started task '$TaskName'. Remove with: Unregister-ScheduledTask $TaskName -Confirm:`$false"
