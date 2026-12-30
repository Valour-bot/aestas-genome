param([switch]$Remove)
$ErrorActionPreference='Stop'
$name="Aestas Live Memory"
if($Remove){Unregister-ScheduledTask -TaskName $name -Confirm:$false;return}
if(Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue){throw 'Task already exists'}
$python=(Get-Command python.exe).Source
$pythonw=Join-Path (Split-Path $python) 'pythonw.exe'
if(Test-Path -LiteralPath $pythonw){$python=$pythonw}
$script=Join-Path $PSScriptRoot 'live.py'
$action=New-ScheduledTaskAction -Execute $python -Argument ('-B -X utf8 "' + $script + '"') -WorkingDirectory $PSScriptRoot
$trigger=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(10) -RepetitionInterval (New-TimeSpan -Minutes 10)
$options=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew
$who=New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $name -Description "Refresh personal memory on file changes and distribute approved skills locally." -Action $action -Trigger @($trigger,(New-ScheduledTaskTrigger -AtLogOn -User $who.UserId)) -Settings $options -Principal $who
