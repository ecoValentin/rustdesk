# Sign Windows binaries with our own Authenticode certificate (eco-it custom client).
# Used by the GitHub workflow when the repository secrets exist:
#   WINDOWS_PFX_BASE64    base64 of the .pfx (certificate + private key)
#   WINDOWS_PFX_PASSWORD  its password
#   WINDOWS_TIMESTAMP_URL optional, default http://timestamp.digicert.com
# Usage: pwsh res/custom/sign-windows.ps1 <dir> [<dir> ...]
param([Parameter(Mandatory = $true, ValueFromRemainingArguments = $true)][string[]]$Dirs)
$ErrorActionPreference = 'Stop'

if (-not $env:WINDOWS_PFX_BASE64) { Write-Output "sign-windows: no WINDOWS_PFX_BASE64, skipping"; exit 0 }
$ts = if ($env:WINDOWS_TIMESTAMP_URL) { $env:WINDOWS_TIMESTAMP_URL } else { 'http://timestamp.digicert.com' }

$signtool = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\signtool.exe" -ErrorAction SilentlyContinue |
  Sort-Object FullName -Descending | Select-Object -First 1
if (-not $signtool) { throw "signtool.exe not found" }

$pfx = Join-Path $env:RUNNER_TEMP "codesign.pfx"
[IO.File]::WriteAllBytes($pfx, [Convert]::FromBase64String($env:WINDOWS_PFX_BASE64))
try {
  $files = foreach ($d in $Dirs) {
    Get-ChildItem $d -Recurse -File -Include *.exe, *.dll, *.msi |
      Where-Object { $_.FullName -notmatch 'RustDeskPrinterDriver|usbmmidd_v2' } |
      Where-Object { (Get-AuthenticodeSignature -LiteralPath $_.FullName).Status -ne 'Valid' }
  }
  if (-not $files) { Write-Output "sign-windows: nothing unsigned in $Dirs"; exit 0 }
  foreach ($f in $files) {
    & $signtool.FullName sign /fd sha256 /td sha256 /tr $ts /f $pfx /p $env:WINDOWS_PFX_PASSWORD /d "RustDesk" $f.FullName
    if ($LASTEXITCODE -ne 0) { throw "signtool failed for $($f.FullName)" }
  }
  foreach ($f in $files) {
    $s = Get-AuthenticodeSignature -LiteralPath $f.FullName
    Write-Output ("sign-windows: {0} -> {1} ({2})" -f $f.Name, $s.Status, $s.SignerCertificate.Subject)
  }
} finally {
  Remove-Item $pfx -Force -ErrorAction SilentlyContinue
}
