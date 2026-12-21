param(
  [Parameter(Mandatory = $true)][string]$ScriptPath,
  [string]$Distro = "Ubuntu"
)

$bytes = [IO.File]::ReadAllBytes((Resolve-Path $ScriptPath))
$b64 = [Convert]::ToBase64String($bytes)
wsl.exe -d $Distro -- bash -lc "echo $b64 | base64 -d | bash"
