$repo = $PSScriptRoot
$targetRoot = "$env:USERPROFILE\.config\opencode\skills"
New-Item -ItemType Directory -Force -Path $targetRoot | Out-Null

Get-ChildItem "$repo\skills" -Directory | ForEach-Object {
    $link = Join-Path $targetRoot $_.Name
    if (Test-Path $link) { Remove-Item $link -Recurse -Force }
    New-Item -ItemType Junction -Path $link -Target $_.FullName | Out-Null
    Write-Host "linked $($_.Name)"
}
