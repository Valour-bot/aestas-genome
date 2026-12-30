param([switch]$Remove)
$ErrorActionPreference='Stop'
$name="Aestas Skill Watch"
if($Remove){Unregister-ScheduledTask -TaskName $name -Confirm:$false;return}
if(Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue){throw 'Task already exists'}
$python=(Get-Command python.exe).Source
$pythonw=Join-Path (Split-Path $python) 'pythonw.exe'
if(Test-Path -LiteralPath $pythonw){$python=$pythonw}
$script=Join-Path $PSScriptRoot 'monitor.py'
$action=New-ScheduledTaskAction -Execute $python -Argument ('-B -X utf8 "' + $script + '" tick') -WorkingDirectory $PSScriptRoot
$trigger=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(10) -RepetitionInterval (New-TimeSpan -Minutes 10)
$options=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -MultipleInstances IgnoreNew
$who=New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $name -Description "Check personal skills, snapshot changes and retry approved releases." -Action $action -Trigger $trigger -Settings $options -Principal $who
