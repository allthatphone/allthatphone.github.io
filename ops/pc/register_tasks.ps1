# Registers the Windows scheduled task (3 runs a day). Run ONCE, only after a dry run succeeded
# and Claude told you the cloud scheduled task has been switched off.
# To remove later:  Unregister-ScheduledTask -TaskName 'AllthatphonePricenotePublish' -Confirm:$false
$run = Join-Path $PSScriptRoot 'run.ps1'
$action   = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument ('-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $run)
$triggers = '08:41', '13:41', '19:41' | ForEach-Object { New-ScheduledTaskTrigger -Daily -At $_ }
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName 'AllthatphonePricenotePublish' -Action $action -Trigger $triggers -Settings $settings -Description 'Allthatphone pricenote: writes and publishes one post per run with claude -p (API key).' -Force
Get-ScheduledTask -TaskName 'AllthatphonePricenotePublish' | Select-Object TaskName, State
