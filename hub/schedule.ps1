param([switch]$Remove)
$ErrorActionPreference='Stop'
$name="Aestas Local Index"
if($Remove){Unregister-ScheduledTask -TaskName $name -Confirm:$false;return}
if(Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue){throw 'Task already exists'}
$python=(Get-Command python.exe).Source
$pythonw=Join-Path (Split-Path $python) 'pythonw.exe'
if(Test-Path -LiteralPath $pythonw){$python=$pythonw}
$script=Join-Path $PSScriptRoot 'maintenance.py'
$action=New-ScheduledTaskAction -Execute $python -Argument ('-B -X utf8 "' + $script + '"') -WorkingDirectory $PSScriptRoot
$trigger=New-ScheduledTaskTrigger -Daily -At '17:45'
$options=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -MultipleInstances IgnoreNew
$who=New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $name -Description "Refresh local memory index, compare versions, apply only pre-approved revisions and refresh the offline dashboard." -Action $action -Trigger $trigger -Settings $options -Principal $who
