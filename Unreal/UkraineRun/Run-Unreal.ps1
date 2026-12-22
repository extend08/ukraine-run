#requires -Version 5.1
<#
.SYNOPSIS
Build Ukraine Run for Unreal Engine 5.7, create missing assets and start the game.
.EXAMPLE
.\Run-Unreal.ps1 -CheckOnly
.EXAMPLE
.\Run-Unreal.ps1 -EngineRoot 'D:\Epic Games\UE_5.7' -BuildOnly
.EXAMPLE
.\Run-Unreal.ps1 -Editor
.EXAMPLE
.\Run-Unreal.ps1 -City poltava-center
Start in a city made by Add-City.cmd.
#>
[CmdletBinding()]
param(
    [string] $EngineRoot,
    [ValidatePattern('^[a-z0-9-]*$')] [string] $City,
    [switch] $CheckOnly,
    [switch] $BuildOnly,
    [switch] $Editor
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Read-DniproManifest([string] $File) {
    if (Test-Path -LiteralPath $File -PathType Leaf) {
        try {
            Get-Content -LiteralPath $File -Raw -Encoding UTF8 | ConvertFrom-Json
        } catch {
            Write-Verbose "Skipped invalid metadata file $File"
        }
    }
}

function Get-DniproEngineCandidates {
    # Epic installations can live outside Program Files, including on another drive.
    $epic = Join-Path $env:ProgramData 'Epic'
    $manifest = Read-DniproManifest (Join-Path $epic 'UnrealEngineLauncher\LauncherInstalled.dat')
    if ($manifest -and $manifest.PSObject.Properties['InstallationList']) {
        foreach ($app in $manifest.InstallationList) {
            if ($app.PSObject.Properties['AppName'] -and $app.AppName -eq 'UE_5.7' -and
                $app.PSObject.Properties['InstallLocation']) { $app.InstallLocation }
        }
    }
    $items = Join-Path $epic 'EpicGamesLauncher\Data\Manifests'
    foreach ($item in Get-ChildItem -LiteralPath $items -Filter '*.item' -File -ErrorAction SilentlyContinue) {
        $app = Read-DniproManifest $item.FullName
        if ($app -and $app.PSObject.Properties['AppName'] -and $app.AppName -eq 'UE_5.7' -and
            $app.PSObject.Properties['InstallLocation']) { $app.InstallLocation }
    }
    foreach ($key in @('HKLM:\SOFTWARE\EpicGames\Unreal Engine\5.7',
                        'HKLM:\SOFTWARE\WOW6432Node\EpicGames\Unreal Engine\5.7')) {
        Get-ItemPropertyValue -LiteralPath $key -Name InstalledDirectory -ErrorAction SilentlyContinue
    }
    $builds = Get-Item -LiteralPath 'HKCU:\Software\Epic Games\Unreal Engine\Builds' -ErrorAction SilentlyContinue
    if ($builds) {
        foreach ($name in $builds.GetValueNames()) { $builds.GetValue($name) }
    }
    foreach ($base in @($env:ProgramW6432, $env:ProgramFiles)) {
        if ($base) { Join-Path $base 'Epic Games\UE_5.7' }
    }
    foreach ($drive in [IO.DriveInfo]::GetDrives()) {
        if ($drive.DriveType -eq 'Fixed' -and $drive.IsReady) {
            Join-Path $drive.Name 'Epic Games\UE_5.7'
        }
    }
}

function Find-DniproEngine([string] $Override) {
    $candidates = if ($Override) { $Override } else { Get-DniproEngineCandidates }
    foreach ($dir in $candidates | Select-Object -Unique) {
        if (-not $dir -or -not (Test-Path -LiteralPath $dir -PathType Container)) { continue }
        $root = (Get-Item -LiteralPath $dir).FullName
        $version = Read-DniproManifest (Join-Path $root 'Engine\Build\Build.version')
        if (-not $version -or -not $version.PSObject.Properties['MajorVersion'] -or
            -not $version.PSObject.Properties['MinorVersion'] -or
            $version.MajorVersion -ne 5 -or $version.MinorVersion -ne 7) { continue }
        $files = @('Engine\Build\BatchFiles\Build.bat', 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe',
                   'Engine\Binaries\Win64\UnrealEditor.exe')
        $missing = @($files | Where-Object { -not (Test-Path -LiteralPath (Join-Path $root $_) -PathType Leaf) })
        if ($missing.Count -eq 0) { return $root }
        Write-Warning ("Incomplete UE 5.7 installation at $root. Missing " + ($missing -join ', '))
    }
}

function Get-DniproMissingAssets {
    foreach ($name in @('BAM.umap', 'M_Base.uasset', 'M_Masked.uasset', 'M_Leaves.uasset', 'M_ArcGlow.uasset', 'M_ArcMist.uasset', 'M_River.uasset', 'M_Canopy.uasset', 'M_Paint.uasset', 'M_Grain.uasset',
        'M_Lacquer.uasset', 'M_WindowPane.uasset', 'M_Textile.uasset', 'M_Scanned.uasset', 'M_RenderedWall.uasset')) {
        $asset = Join-Path $PSScriptRoot "Content\Dnipro\$name"
        if (-not (Test-Path -LiteralPath $asset -PathType Leaf) -or
            (Get-Item -LiteralPath $asset).Length -eq 0) { $name }
    }
    # Hidden block copies that give Lumen its distance fields.
    if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'Content\DniproData\lumen.json') -PathType Leaf)) { 'lumen.json' }
}

try {
    # The portable SDK, when present, applies to this build process only.
    $localSdk = Join-Path $PSScriptRoot 'Saved\AutoSDK'
    if (-not $env:UE_SDKS_ROOT -and (Test-Path -LiteralPath (Join-Path $localSdk 'HostWin64\Win64\Windows Kits\NETFXSDK\4.6.2\Include\um\mscoree.h'))) {
        $env:UE_SDKS_ROOT = $localSdk
    }
    $root = Find-DniproEngine $EngineRoot
    if (-not $root) {
        if ($EngineRoot) { Write-Host "Checked only the specified engine root: $EngineRoot" }
        Write-Host 'Unreal Engine 5.7 for Windows was not found.' -ForegroundColor Yellow
        Write-Host 'Install UE 5.7 from the Unreal Engine Library in Epic Games Launcher.'
        Write-Host 'For an existing custom installation use Start.cmd -EngineRoot "D:\Epic Games\UE_5.7".'
        Write-Host 'The engine root is the folder containing the Engine subfolder.'
        exit 2
    }
    Write-Host "Unreal Engine 5.7: $root"
    $project = Join-Path $PSScriptRoot 'UkraineRun.uproject'
    $setup = Join-Path $PSScriptRoot 'Tools\setup_assets.py'
    $builder = Join-Path $root 'Engine\Build\BatchFiles\Build.bat'
    $commandlet = Join-Path $root 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
    $editorExe = Join-Path $root 'Engine\Binaries\Win64\UnrealEditor.exe'
    # A failed commandlet can leave all three files, including a blank level.
    # Ask the idempotent Python setup to resume on the next successful build.
    $pending = Join-Path $PSScriptRoot 'Saved\UkraineRun-setup.pending'
    $missing = @(Get-DniproMissingAssets)
    $needsSetup = $missing.Count -gt 0 -or (Test-Path -LiteralPath $pending -PathType Leaf)
    foreach ($file in @($project, (Join-Path $PSScriptRoot 'Content\DniproData\world.json'),
                        (Join-Path $PSScriptRoot 'Content\DniproData\fleet.json'),
                        # Written last by Setup.cmd, so the preparation has finished.
                        (Join-Path $PSScriptRoot 'Content\DniproData\Models\Arcade\dummy.dmesh'))) {
        if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing project file: $file. In a fresh checkout run Setup.cmd in the repository root first." }
    }
    # The first city lies in DniproData itself, the others in Cities.
    if ($City -eq 'kamianske-bam') { $City = '' ; $argsCity = ' -City=kamianske-bam' }
    elseif ($City) { $argsCity = " -City=$City" }
    else { $argsCity = '' }
    $cityData = Join-Path $PSScriptRoot "Content\DniproData\Cities\$City"
    if ($City -and -not (Test-Path -LiteralPath (Join-Path $cityData 'fleet.json') -PathType Leaf)) {
        throw "The city $City is not built yet. Run Add-City.cmd $City in the repository root first."
    }
    if ($needsSetup) {
        if (-not (Test-Path -LiteralPath $setup -PathType Leaf)) { throw "Missing asset script: $setup" }
        if ($missing.Count -gt 0) { Write-Host ('First launch will prepare: ' + ($missing -join ', ')) }
        else { Write-Host 'The next build will resume interrupted asset preparation.' }
    }
    if ($CheckOnly) {
        Write-Host 'Editor, build script and project inputs found. No build or launch requested.'
        exit 0
    }

    Write-Host 'Building UkraineRunEditor for Win64 Development...'
    & $builder UkraineRunEditor Win64 Development "-Project=$project" -WaitMutex -NoHotReloadFromIDE
    if ($LASTEXITCODE -ne 0) { throw "Build.bat failed with exit code $LASTEXITCODE. See the build output above." }

    if ($needsSetup) {
        Write-Host 'Preparing the BAM map and materials. First-time shader compilation can take several minutes.'
        [void][IO.Directory]::CreateDirectory((Split-Path -Parent $pending))
        Set-Content -LiteralPath $pending -Encoding ASCII -Value 'Ukraine Run asset preparation in progress.'
        # Pass quoted paths after -script= even on Windows PowerShell 5.1.
        $argsSetup = '"{0}" /Engine/Maps/Entry -run=pythonscript -script="{1}" -unattended -nosplash -nop4' -f $project, $setup.Replace('\','/')
        $job = Start-Process -FilePath $commandlet -ArgumentList $argsSetup -WorkingDirectory $PSScriptRoot `
            -WindowStyle Hidden -Wait -PassThru
        $missing = @(Get-DniproMissingAssets)
        if ($job.ExitCode -ne 0 -or $missing.Count -ne 0) {
            if ($missing.Count -gt 0) { Write-Host ('Assets still missing: ' + ($missing -join ', ')) }
            throw "Map setup failed with exit code $($job.ExitCode). See $PSScriptRoot\Saved\Logs\UkraineRun.log"
        }
        Remove-Item -LiteralPath $pending
    }
    if ($City -and -not (Test-Path -LiteralPath (Join-Path $cityData 'lumen.json') -PathType Leaf)) {
        Write-Host "Preparing the light of $City. This takes a few minutes, once after each change of the city."
        $light = (Join-Path $PSScriptRoot 'Tools\lumen_proxies.py').Replace('\','/')
        $argsLight = '"{0}" /Engine/Maps/Entry -run=pythonscript -script="{1}"{2} -unattended -nosplash -nop4' -f $project, $light, $argsCity
        $job = Start-Process -FilePath $commandlet -ArgumentList $argsLight -WorkingDirectory $PSScriptRoot `
            -WindowStyle Hidden -Wait -PassThru
        if ($job.ExitCode -ne 0 -or -not (Test-Path -LiteralPath (Join-Path $cityData 'lumen.json') -PathType Leaf)) {
            throw "Preparing the light failed with exit code $($job.ExitCode). See $PSScriptRoot\Saved\Logs\UkraineRun.log"
        }
    }
    if ($BuildOnly) { Write-Host 'Build and map preparation complete.'; exit 0 }

    $argsPlay = '"{0}" /Game/Dnipro/BAM{1}' -f $project, $argsCity
    if (-not $Editor) { $argsPlay += ' -game -windowed -ResX=1600 -ResY=900 -log' }
    Start-Process -FilePath $editorExe -ArgumentList $argsPlay -WorkingDirectory $PSScriptRoot
} catch {
    [Console]::Error.WriteLine("Ukraine Run: " + $_.Exception.Message)
    exit 1
}
