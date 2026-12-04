# SPDX-License-Identifier: GPL-3.0-or-later
# KingLife texture pack builder: gets the generator kit and the upscale model, then builds a pack.
# The launcher (Texture packs > Build a texture pack...) starts this script; it also works by hand:
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File texpack.ps1 -Gpu nvidia -Name "UltraSharp 4x"
#
# Kit = the Windows kit of The Last Guardian port's generator (github.com/tabnul/ps4-texturepack-generator,
# release kit-v1, GPL-2.0-or-later; Python, PyTorch, spandrel, texconv). Model = 4x-UltraSharp by Kim2091
# (CC BY-NC-SA 4.0: no commercial use). Both are checked with SHA-256 before use.
# Everything is written as lines to <packs>\<name>.build.log (and to the console).
param(
    [ValidateSet('nvidia', 'amd', 'cpu')][string]$Gpu = 'nvidia',
    [Parameter(Mandatory = $true)][string]$Name,
    [string]$Game = '',            # folder with content\ (default: the folder the port reads)
    [string]$Packs = '',           # texture_packs folder (default: %LOCALAPPDATA%\WiiCompiled\texture_packs)
    [string]$KitRoot = '',         # default: %LOCALAPPDATA%\KingLife\texpack-kit
    [ValidateSet(2, 4, 6, 8)][int]$Scale = 4,
    [ValidateSet(2048, 4096, 8192)][int]$MaxSize = 4096,
    [int]$MinSize = 1,
    [int]$Jobs = 1,
    [int]$EncodeJobs = 6,
    [switch]$All,
    [string]$Only = '',
    [switch]$Clean,
    [switch]$NoNormalMaps,         # leave out the terrain and building normal maps (<name>_n.dds)
    [switch]$KitOnly
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$userData = Join-Path $env:LOCALAPPDATA 'WiiCompiled'
if (-not $Packs) { $Packs = Join-Path $userData 'texture_packs' }
# Shared by all installations, outside them: a reinstall keeps the kit.
if (-not $KitRoot) { $KitRoot = Join-Path $env:LOCALAPPDATA 'KingLife\texpack-kit' }
New-Item -ItemType Directory -Force $Packs | Out-Null
$logFile = Join-Path $Packs "$Name.build.log"

function Write-Log([string]$text) {
    $line = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $text
    [Console]::Out.WriteLine($line)  # stdout, read line by line by the launcher
    Add-Content -LiteralPath $logFile -Value $line -Encoding UTF8
}

# Pinned from kit-v1 (the release is never replaced). URL base + part list + sha256.
$release = 'https://github.com/tabnul/ps4-texturepack-generator/releases/download/kit-v1'
$kits = @{
    nvidia = @{ Part = 'kit-windows-nvidia.tar.xz.000'; Size = 1913954552; Unpacked = 4692253776;
                Sha = '779571e186b878110e38990aee0b29be483d1825c131478afa6e670e0160612f' }
    amd    = @{ Part = 'kit-windows-amd.tar.xz.000'; Size = 169694128; Unpacked = 1442804283;
                Sha = 'fa460a538240f9e00fc9fdf69567c22df5bc62e1c099ab29395e08c9735156f3' }
    cpu    = @{ Part = 'kit-windows-cpu.tar.xz.000'; Size = 129254784; Unpacked = 732968071;
                Sha = '93f58fce96f84d8c111db7b9a29bcec1be54e439af5c98afbd068286dfc8a5d2' }
}
$model = @{ Name = '4x-UltraSharp.safetensors'; Size = 66864028;
            Url = 'https://huggingface.co/Kim2091/UltraSharp/resolve/main/4x-UltraSharp.safetensors';
            Sha = '36a340b5509b699d2c06cb445ddc1d3d39199ac734d889ed6d7915f60e05bcbc' }

function Get-Checked([string]$url, [string]$file, [long]$size, [string]$sha) {
    if ((Test-Path -LiteralPath $file) -and (Get-Item -LiteralPath $file).Length -eq $size) {
        if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -eq $sha) { return }
        Remove-Item -LiteralPath $file
    }
    Write-Log ("download {0} ({1:N0} MB)" -f (Split-Path -Leaf $file), ($size / 1MB))
    # curl.exe ships with Windows 10 1803 and later. -C - continues a stopped download.
    & curl.exe -L --fail --retry 4 --retry-delay 5 -C - -s -S -o $file $url
    if ($LASTEXITCODE) { throw "download failed: $url (curl exit $LASTEXITCODE)" }
    if ((Get-Item -LiteralPath $file).Length -ne $size -or
        (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $sha) {
        Remove-Item -LiteralPath $file
        throw "the downloaded file does not have the expected SHA-256: $url"
    }
    Write-Log "checked $(Split-Path -Leaf $file) (SHA-256 OK)"
}

try {
    $kit = $kits[$Gpu]
    $kitDir = Join-Path $KitRoot $Gpu
    $python = Join-Path $kitDir 'python\python.exe'
    $ready = Join-Path $kitDir 'kinglife-kit.ok'
    if (-not (Test-Path -LiteralPath $ready)) {
        New-Item -ItemType Directory -Force $KitRoot | Out-Null
        $free = (Get-PSDrive -Name ((Resolve-Path $KitRoot).Drive.Name)).Free
        if ($free -lt ($kit.Size + $kit.Unpacked)) {
            throw ("not enough disk space for the kit: {0:N1} GB free, {1:N1} GB needed" -f ($free / 1GB),
                   (($kit.Size + $kit.Unpacked) / 1GB))
        }
        $archive = Join-Path $KitRoot $kit.Part
        Get-Checked "$release/$($kit.Part)" $archive $kit.Size $kit.Sha
        Write-Log "unpacking the $Gpu kit"
        if (Test-Path -LiteralPath $kitDir) { Remove-Item -Recurse -Force -LiteralPath $kitDir }
        New-Item -ItemType Directory -Force $kitDir | Out-Null
        & "$env:SystemRoot\System32\tar.exe" -xf $archive -C $kitDir
        if ($LASTEXITCODE -or -not (Test-Path -LiteralPath $python)) { throw "could not unpack $archive" }
        Remove-Item -LiteralPath $archive
        Set-Content -LiteralPath $ready -Value "kit-v1 $Gpu" -Encoding ASCII
        Write-Log "kit ready in $kitDir"
    }
    $modelFile = Join-Path $kitDir "generator\models\$($model.Name)"
    New-Item -ItemType Directory -Force (Split-Path $modelFile) | Out-Null
    Get-Checked $model.Url $modelFile $model.Size $model.Sha
    if ($KitOnly) { Write-Log 'kit and model ready'; exit 0 }

    if (-not $Game) {
        # The port reads <dvd root>\..\content; for KingLife that is the lifeking-data folder.
        $Game = Join-Path $PSScriptRoot '..\..\lifeking-data'
        if (-not (Test-Path (Join-Path $Game 'content'))) { throw 'game files not found: use -Game <folder with content>' }
    }
    $Game = (Resolve-Path -LiteralPath $Game).Path
    $pack = Join-Path $Packs $Name
    $texconv = Join-Path $kitDir 'generator\bin\texconv.exe'
    $script = Join-Path $PSScriptRoot 'lk_texpack.py'
    $argsList = @('-E', '-s', $script, '--model', $modelFile, '--texconv', $texconv, '--device',
                  $(if ($Gpu -eq 'nvidia') { 'cuda' } elseif ($Gpu -eq 'amd') { 'directml' } else { 'cpu' }),
                  'make', $Game, $pack, '--scale', $Scale, '--max-size', $MaxSize, '--min-size', $MinSize,
                  '--jobs', $Jobs, '--encode-jobs', $EncodeJobs)
    if ($All) { $argsList += '--all' }
    if ($Only) { $argsList += @('--only', $Only) }
    if ($Clean) { $argsList += '--clean' }
    Write-Log "building `"$Name`" from $Game"
    $env:PYTHONUNBUFFERED = '1'
    # Windows PowerShell turns each stderr line of a program into an error record: with 'Stop' the
    # first Python warning would end the build, so take them as plain lines here.
    $ErrorActionPreference = 'Continue'
    & $python @argsList 2>&1 | ForEach-Object { Write-Log "$_" }
    $code = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    $LASTEXITCODE = $code
    if ($LASTEXITCODE) { throw "the builder stopped with exit code $LASTEXITCODE" }
    if (-not $NoNormalMaps) {
        # Normal maps for terrain and buildings (<name>_n.dds), lit by the sun in the game
        # (F10 > Video > Normal maps, F7), made from the upscaled textures in <pack>.work.
        Write-Log 'making normal maps for terrain and buildings'
        $normalScript = Join-Path $PSScriptRoot 'make_normal_maps.py'
        $work = Join-Path $Packs ($Name + '.work')
        $ErrorActionPreference = 'Continue'
        & $python -E -s $normalScript $work $pack --texconv $texconv 2>&1 | ForEach-Object { Write-Log "$_" }
        $code = $LASTEXITCODE
        $ErrorActionPreference = 'Stop'
        if ($code) { throw "the normal map step stopped with exit code $code" }
    }
    Write-Log 'BUILD OK'
} catch {
    Write-Log "ERROR: $($_.Exception.Message)"
    exit 1
}
