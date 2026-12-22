#requires -Version 5.1
<#
.SYNOPSIS
Install the two Ukraine Run files into the current user's NWN:EE profile.
.EXAMPLE
.\Install-NWN.ps1 -HomeDir 'D:\Games\NWN User Data'
#>
[CmdletBinding()]
param([string] $HomeDir)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Find-DniproProfile {
    # Windows Known Folders accounts for localized names and folder redirection.
    $documents = @([Environment]::GetFolderPath('MyDocuments'))
    foreach ($root in @($env:OneDrive, $env:OneDriveConsumer, $env:OneDriveCommercial, $env:USERPROFILE)) {
        if ($root) { $documents += Join-Path $root 'Documents' }
    }
    $candidates = @()
    foreach ($directory in $documents) {
        if (-not $directory) { continue }
        $profileDir = Join-Path $directory 'Neverwinter Nights'
        if (-not (Test-Path -LiteralPath $profileDir -PathType Container)) { continue }
        if (Test-Path -LiteralPath (Join-Path $profileDir 'settings.tml') -PathType Leaf) {
            return $profileDir
        }
        foreach ($marker in @('nwn.ini', 'nwnplayer.ini', 'modules', 'hak', 'localvault')) {
            if (Test-Path -LiteralPath (Join-Path $profileDir $marker)) {
                $candidates += $profileDir
                break
            }
        }
    }
    if ($candidates.Count) { return $candidates[0] }
    throw ('No Neverwinter Nights user profile found. Start NWN:EE once, exit, and retry. ' +
           'For a custom profile run Install-NWN.cmd -HomeDir "D:\Path\To\Profile".')
}

function Get-DniproHash([string] $Path) {
    $stream = [IO.File]::OpenRead($Path)
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        return [BitConverter]::ToString($sha.ComputeHash($stream))
    } finally {
        $sha.Dispose()
        $stream.Dispose()
    }
}

function Test-DniproArchive([string] $Path, [string] $Kind) {
    $stream = [IO.File]::OpenRead($Path)
    try {
        $header = New-Object byte[] 160
        if ($stream.Read($header, 0, 160) -ne 160 -or
            [Text.Encoding]::ASCII.GetString($header, 0, 8) -ne "$Kind V1.0") {
            throw "Invalid $Kind archive at $Path"
        }
        $entries = [BitConverter]::ToUInt32($header, 16)
        $table = [BitConverter]::ToUInt32($header, 28)
        if ($entries -eq 0 -or $table -lt 160 -or $table + 8L * $entries -gt $stream.Length) {
            throw "Incomplete $Kind archive at $Path"
        }
        $stream.Position = $table + 8L * ($entries - 1)
        $record = New-Object byte[] 8
        if ($stream.Read($record, 0, 8) -ne 8 -or
            [long][BitConverter]::ToUInt32($record, 0) + [BitConverter]::ToUInt32($record, 4) -gt $stream.Length) {
            throw "Truncated $Kind archive at $Path"
        }
    } finally {
        $stream.Dispose()
    }
}

if (-not $HomeDir) { $HomeDir = Find-DniproProfile }
if (-not (Test-Path -LiteralPath $HomeDir -PathType Container)) {
    throw "Choose an existing NWN:EE user data folder. Cannot find $HomeDir"
}
$HomeDir = (Get-Item -LiteralPath $HomeDir).FullName
if ($HomeDir -eq $PSScriptRoot) { throw 'Choose your NWN:EE user data folder, not this package.' }
Write-Host "NWN:EE profile   $HomeDir"

# Validate the entire package before making changes.
$files = foreach ($relative in @('hak\dkcity.hak', 'modules\Ukraine Run.mod')) {
    $source = Join-Path $PSScriptRoot $relative
    $target = Join-Path $HomeDir $relative
    Test-DniproArchive $source ([IO.Path]::GetExtension($relative).Substring(1).ToUpperInvariant())
    if (Test-Path -LiteralPath $target -PathType Container) { throw "$target is a directory." }
    [pscustomobject]@{
        Source = $source
        Target = $target
        Hash = Get-DniproHash $source
    }
}

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
foreach ($file in $files) {
    $target = $file.Target
    if ([IO.File]::Exists($target) -and
        (Get-DniproHash $target) -eq $file.Hash) {
        Write-Host "Already current  $target"
        continue
    }
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target))
    $temporary = "$target.$([guid]::NewGuid()).tmp"
    try {
        [IO.File]::Copy($file.Source, $temporary)
        if ((Get-DniproHash $temporary) -ne $file.Hash) {
            throw "Verification failed for $target"
        }
        if ([IO.File]::Exists($target)) {
            $backup = "$target.$stamp.bak"
            if ([IO.File]::Exists($backup)) { throw "Backup already exists at $backup" }
            [IO.File]::Replace($temporary, $target, $backup)
            Write-Host "Backup           $backup"
        } else {
            [IO.File]::Move($temporary, $target)
        }
        Write-Host "Installed        $target"
    } finally {
        if ([IO.File]::Exists($temporary)) { Remove-Item -LiteralPath $temporary }
    }
}
Write-Host 'Ready. Start Neverwinter Nights: Enhanced Edition and select Ukraine Run under Other Modules.'
