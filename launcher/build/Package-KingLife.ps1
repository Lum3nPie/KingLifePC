# Makes the KingLife launcher package (maintainer PC): launcher\dist\KingLife-<version>.
#
#   KingLife Launcher.exe     the launcher (self-contained .NET 8, single file)
#   Toolkit\                  llvm-mingw, CMake, Ninja, the translator, the Visual C++ runtime DLLs
#   BuildWorkspace\           KingLifeBuild.ps1, NativeBuildFlags.ps1, patch-rules.json, runtime\, aurora-main\,
#                             projects\lifeking\, Dependencies\ (pinned sources + precompiled aurora/runtime)
#
# The package never holds game code or game data: the player's PC translates and compiles their own
# main.dol (KingLifeBuild.ps1). The last step checks that.
#
# Inputs: the WiiCompiled clone with the lifeking changes (port\Wiicompiled, local branch lifeking), the
# scripts of this repository (port\tools). Upstream WiiCompiled scripts are called, never changed:
# Launcher\Prepare-PortableTools.ps1, Prepare-Dependencies.ps1, Prepare-NativePrebuilt.ps1 (cached in
# port\Wiicompiled\Launcher\artifacts). Their Mario Kart Wii checks (Test-PinnedFacts, recomp.yml pins
# of the MKW projects) belong to Build-Installer.ps1, which this script replaces.
#
# Usage: pwsh launcher/build/Package-KingLife.ps1 [-Zip] [-CheckOnly <extracted package>] [-WiiCompiled <clone>] [-VcRuntimeDirectory <dir>]
[CmdletBinding(PositionalBinding = $false)]
param(
    [string]$WiiCompiled,
    [string]$VcRuntimeDirectory,
    [switch]$Zip,
    # Only run the game code/data check on an extracted package folder.
    [string]$CheckOnly
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 3.0

$repoRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$launcherDir = Join-Path $repoRoot 'launcher'
if (-not $WiiCompiled) { $WiiCompiled = Join-Path $repoRoot '..\port\Wiicompiled' }
$WiiCompiled = [IO.Path]::GetFullPath($WiiCompiled)
$upstream = Join-Path $WiiCompiled 'Launcher'
. (Join-Path $upstream 'NativeBuildFlags.ps1')

$version = ([xml](Get-Content -LiteralPath (Join-Path $launcherDir 'KingLifeLauncher.csproj') -Raw)).Project.PropertyGroup.Version
$version = ($version -split '\.')[0..1] -join '.'
$artifacts = Join-Path $upstream 'artifacts'
$portableTools = Join-Path $artifacts 'portable-tools'
$dependencySources = Join-Path $artifacts 'dependencies'
$distRoot = Join-Path $launcherDir 'dist'
$dist = Join-Path $distRoot "KingLife-$version"
$work = Join-Path $distRoot '_work'
$toolkit = Join-Path $dist 'Toolkit'
$workspace = Join-Path $dist 'BuildWorkspace'
$requiredDependencies = @('abseil-cpp','cppwinrt','dawn_prebuilt','fmt','freetype','imgui','libusb','native_prebuilt',
    'png','SDL','sqlite3','tracy','xxhash','zlib','zstd')
$started = Get-Date

function Step([string]$Text) { Write-Host ("[{0:mm\:ss}] {1}" -f ((Get-Date) - $started), $Text) }

function Copy-Tree([string]$Source, [string]$Destination, [string[]]$ExcludeDirectories = @()) {
    # robocopy: fast, keeps nothing but the files. Exit codes below 8 are success.
    $arguments = @($Source, $Destination, '/E', '/NFL', '/NDL', '/NJH', '/NJS', '/NP', '/R:1', '/W:1')
    if ($ExcludeDirectories.Count -gt 0) { $arguments += '/XD'; $arguments += $ExcludeDirectories }
    & robocopy @arguments | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "Copying $Source failed (robocopy $LASTEXITCODE)." }
    $global:LASTEXITCODE = 0
}

function Assert-Inside([string]$Path, [string]$Root) {
    $full = [IO.Path]::GetFullPath($Path).TrimEnd('\') + '\'
    if (-not $full.StartsWith([IO.Path]::GetFullPath($Root).TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to remove a folder outside $Root : $Path"
    }
}

function Get-RuntimeSourceFingerprint([string]$RuntimeDirectory, [string]$DependenciesDirectory) {
    $arguments = @("-DMKW_RUNTIME_DIR=$(ConvertTo-MkwCMakePath $RuntimeDirectory)")
    $cppWinRt = Join-Path $DependenciesDirectory 'cppwinrt'
    if (Test-Path -LiteralPath (Join-Path $cppWinRt 'winrt\base.h') -PathType Leaf) {
        $arguments += "-DMKW_CPPWINRT_INCLUDE_DIR=$(ConvertTo-MkwCMakePath $cppWinRt)"
    }
    $arguments += @('-P', (ConvertTo-MkwCMakePath (Join-Path $RuntimeDirectory 'cmake\RuntimeFingerprint.cmake')))
    $output = @(& (Join-Path $portableTools 'CMake\bin\cmake.exe') @arguments)
    if ($LASTEXITCODE -ne 0) { throw "Runtime fingerprinting failed with exit code $LASTEXITCODE." }
    $line = $output | Where-Object { "$_" -match '^runtime_fingerprint=[0-9a-f]{64}$' } | Select-Object -First 1
    if (-not $line) { throw "RuntimeFingerprint.cmake printed no fingerprint: $($output -join ' ')" }
    return "$line".Substring('runtime_fingerprint='.Length)
}

function Test-NativePrebuiltCurrent([string]$PackageDirectory) {
    $provenancePath = Join-Path $PackageDirectory 'provenance.json'
    if (-not (Test-Path -LiteralPath $provenancePath -PathType Leaf)) { return $false }
    $p = Get-Content -LiteralPath $provenancePath -Raw | ConvertFrom-Json
    foreach ($name in @('DawnRuntimeSha256', 'AuroraSourceFingerprint', 'ThirdPartySourceFingerprint', 'RuntimeSourceFingerprint')) {
        if ($null -eq $p.PSObject.Properties[$name]) { return $false }
    }
    return ($p.CompilerSha256 -eq (Get-MkwFileSha256 (Join-Path $portableTools 'llvm-mingw\bin\clang-22.exe'))) -and
        ($p.FlagFingerprint -eq (Get-MkwNativeFlagFingerprint)) -and
        ($p.DawnRuntimeSha256 -eq (Get-MkwDawnRuntimeSha256 $dependencySources)) -and
        ($p.AuroraSourceFingerprint -eq (Get-MkwAuroraSourceFingerprint (Join-Path $WiiCompiled 'aurora-main'))) -and
        ($p.ThirdPartySourceFingerprint -eq (Get-MkwThirdPartySourceFingerprint (Join-Path $WiiCompiled 'runtime\third_party'))) -and
        ($p.RuntimeSourceFingerprint -eq (Get-RuntimeSourceFingerprint (Join-Path $WiiCompiled 'runtime') $dependencySources))
}

function Resolve-VcRuntime([string]$Requested) {
    if ($Requested) {
        $resolved = [IO.Path]::GetFullPath($Requested)
        Assert-File (Join-Path $resolved 'vcruntime140.dll') 'Visual C++ runtime'
        return $resolved
    }
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (-not (Test-Path -LiteralPath $vswhere)) { return $null }
    $installation = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath |
        Select-Object -First 1
    if (-not $installation) { return $null }
    $redistRoot = Join-Path $installation 'VC\Redist\MSVC'
    if (-not (Test-Path -LiteralPath $redistRoot)) { return $null }
    $candidate = Get-ChildItem -LiteralPath $redistRoot -Directory -Recurse | Where-Object {
        $_.Parent.Name -eq 'x64' -and $_.Name -match '^Microsoft\.VC\d+\.CRT$' -and
        (Test-Path (Join-Path $_.FullName 'vcruntime140.dll')) -and (Test-Path (Join-Path $_.FullName 'msvcp140.dll'))
    } | Sort-Object FullName -Descending | Select-Object -First 1
    if ($candidate) { return $candidate.FullName } else { return $null }
}

function Test-PackageClean([string]$Root) {
    $problems = [Collections.Generic.List[string]]::new()
    $forbiddenExtensions = @('.dol', '.app', '.tmd', '.tik', '.wad', '.rel', '.arc', '.brres', '.brlyt', '.brlan', '.tpl',
        '.bnr', '.brsar', '.brstm', '.thp', '.u8', '.szs')
    # The build's game inputs and outputs (main.dol, translation) live in these workspace folders; game data in the others.
    $forbiddenWorkspaceFolders = @('Assets', 'generated', 'native-build', 'cpu-probe')
    $forbiddenDirectories = @('lifeking-data', 'lifeking-mod60', 'build_shards')
    # SHA-1 of every pinned content of the game and the add-on (launcher\Core\Pins.cs) + main.dol.
    $pins = [regex]::Matches((Get-Content -LiteralPath (Join-Path $launcherDir 'Core\Pins.cs') -Raw), '"([0-9a-fA-F]{40})"') |
        ForEach-Object { $_.Groups[1].Value.ToLowerInvariant() }
    $pinSet = [Collections.Generic.HashSet[string]]::new([string[]]@($pins))
    $sha1 = [Security.Cryptography.SHA1]::Create()
    $fileCount = 0
    foreach ($file in Get-ChildItem -LiteralPath $Root -Recurse -File -Force) {
        $fileCount++
        $relative = $file.FullName.Substring($Root.Length + 1)
        if ($forbiddenExtensions -contains $file.Extension.ToLowerInvariant()) { $problems.Add("game file type: $relative") }
        $parts = $relative.Split('\')
        if ($parts.Length -gt 2 -and $parts[0] -eq 'BuildWorkspace' -and $forbiddenWorkspaceFolders -contains $parts[1]) {
            $problems.Add("game-derived folder: $relative")
        }
        foreach ($part in $parts | Select-Object -SkipLast 1) {
            if ($forbiddenDirectories -contains $part) { $problems.Add("game-derived folder: $relative"); break }
        }
        if ($file.Length -gt 0 -and $file.Length -le 64MB -and $pinSet.Count -gt 0) {
            $stream = [IO.File]::OpenRead($file.FullName)
            try { $hash = ([BitConverter]::ToString($sha1.ComputeHash($stream)) -replace '-', '').ToLowerInvariant() } finally { $stream.Dispose() }
            if ($pinSet.Contains($hash)) { $problems.Add("game content (pinned SHA-1): $relative") }
        }
    }
    # Decompiled/translated code would carry the translator's function names (fn_8xxxxxxx).
    $translated = Get-ChildItem -LiteralPath (Join-Path $Root 'BuildWorkspace') -Recurse -File -Include *.cpp, *.c, *.h, *.inc, *.S |
        Select-String -Pattern '\bfn_80[0-9A-Fa-f]{6}\(' -List | Select-Object -ExpandProperty Path
    foreach ($path in @($translated)) { if ($path) { $problems.Add("translated code? $($path.Substring($Root.Length + 1))") } }
    if ($problems.Count -gt 0) {
        $problems | ForEach-Object { Write-Host "  $_" }
        throw "The package holds game code or data ($($problems.Count) problem(s)); nothing was shipped."
    }
    Write-Host "  $fileCount files checked, $($pinSet.Count) pinned contents, none found"
}

if ($CheckOnly) {
    # Check an extracted copy of the package (for example from the zip) and stop.
    Test-PackageClean ([IO.Path]::GetFullPath($CheckOnly))
    return
}

Assert-File (Join-Path $WiiCompiled 'runtime\CMakeLists.txt') 'WiiCompiled runtime (lifeking branch)'
Assert-File (Join-Path $WiiCompiled 'projects\lifeking\recomp.yml') 'lifeking translation project'

Step '1/8 Portable build tools and pinned dependency sources (cached)'
& (Join-Path $upstream 'Prepare-PortableTools.ps1') -Destination $portableTools
& (Join-Path $upstream 'Prepare-Dependencies.ps1') -Destination $dependencySources

Step '2/8 Precompiled aurora, third-party and runtime libraries'
$nativePrebuilt = Join-Path $dependencySources 'native_prebuilt'
if (Test-NativePrebuiltCurrent $nativePrebuilt) {
    Write-Host '  up to date'
} else {
    # Prepare-NativePrebuilt.ps1 splits Ninja's command lines on spaces, so a clone path with a space
    # ("My Life As A King") breaks its harvest: run it through a junction with a plain path.
    $root = $WiiCompiled
    if ($WiiCompiled.Contains(' ')) {
        $root = Join-Path $env:ProgramData 'KingLife\wiicompiled'
        $existing = Get-Item -LiteralPath $root -Force -ErrorAction SilentlyContinue
        if ($null -ne $existing -and ($existing.LinkType -ne 'Junction' -or
                -not [string]::Equals([IO.Path]::GetFullPath(@($existing.Target)[0]).TrimEnd('\'), $WiiCompiled, [StringComparison]::OrdinalIgnoreCase))) {
            throw "$root exists and is not a junction to $WiiCompiled; remove it."
        }
        if ($null -eq $existing) {
            [IO.Directory]::CreateDirectory((Split-Path -Parent $root)) | Out-Null
            New-Item -ItemType Junction -Path $root -Target $WiiCompiled | Out-Null
        }
        Write-Host "  through $root"
    }
    Push-Location $root
    try {
        & (Join-Path $root 'Launcher\Prepare-NativePrebuilt.ps1') `
            -PortableToolsDirectory (Join-Path $root 'Launcher\artifacts\portable-tools') `
            -DependencySourceDirectory (Join-Path $root 'Launcher\artifacts\dependencies')
    } finally { Pop-Location }
    if (-not (Test-NativePrebuiltCurrent $nativePrebuilt)) { throw 'The precompiled package does not match the runtime sources.' }
}
foreach ($name in $requiredDependencies) { Assert-Directory (Join-Path $dependencySources $name) "Pinned dependency $name" }

Step '3/8 Clean output folder'
if (Test-Path -LiteralPath $distRoot) {
    foreach ($old in @($dist, $work)) {
        if (Test-Path -LiteralPath $old) { Assert-Inside $old $distRoot; Remove-Item -LiteralPath $old -Recurse -Force }
    }
}
[IO.Directory]::CreateDirectory($dist) | Out-Null
[IO.Directory]::CreateDirectory($work) | Out-Null

Step '4/8 Publishing the translator and the launcher'
& dotnet publish (Join-Path $WiiCompiled 'translator\src\Translator.Cli\Translator.Cli.csproj') -c Release -r win-x64 `
    --self-contained true -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true `
    -p:EnableCompressionInSingleFile=true -p:DebugType=None -o (Join-Path $work 'translator') | Out-Host
if ($LASTEXITCODE -ne 0) { throw "Translator publish failed ($LASTEXITCODE)." }
$icon = Join-Path $WiiCompiled 'runtime\resources\KingLife.ico'
if (Test-Path -LiteralPath $icon) { Copy-Item -LiteralPath $icon -Destination (Join-Path $launcherDir 'KingLife.ico') -Force }
& dotnet publish (Join-Path $launcherDir 'KingLifeLauncher.csproj') -c Release -o (Join-Path $work 'launcher') | Out-Host
if ($LASTEXITCODE -ne 0) { throw "Launcher publish failed ($LASTEXITCODE)." }
Copy-Item -LiteralPath (Join-Path $work 'launcher\KingLife Launcher.exe') -Destination $dist

Step '5/8 Toolkit'
foreach ($name in @('llvm-mingw', 'CMake', 'Ninja')) { Copy-Tree (Join-Path $portableTools $name) (Join-Path $toolkit $name) }
Copy-Item -LiteralPath (Join-Path $portableTools 'README-LICENSES.txt') -Destination $toolkit
# Not part of the build graph: debuggers, Python bindings, the CMake GUI.
foreach ($unused in @((Join-Path $toolkit 'llvm-mingw\python'), (Join-Path $toolkit 'CMake\bin\cmake-gui.exe'))) {
    if (Test-Path -LiteralPath $unused) { Remove-Item -LiteralPath $unused -Recurse -Force }
}
Get-ChildItem -LiteralPath (Join-Path $toolkit 'llvm-mingw\bin') -File |
    Where-Object { $_.Name -like 'lldb*' -or $_.Name -like 'liblldb*' } | Remove-Item -Force
[IO.Directory]::CreateDirectory((Join-Path $toolkit 'Translator')) | Out-Null
Copy-Item -LiteralPath (Join-Path $work 'translator\Translator.Cli.exe') -Destination (Join-Path $toolkit 'Translator')
$vcRuntime = Resolve-VcRuntime $VcRuntimeDirectory
if ($vcRuntime) {
    # webgpu_dawn.dll and dxcompiler.dll are MSVC builds: ship the redistributable runtime next to the game.
    [IO.Directory]::CreateDirectory((Join-Path $toolkit 'Redist')) | Out-Null
    Copy-Item -Path (Join-Path $vcRuntime '*.dll') -Destination (Join-Path $toolkit 'Redist')
    foreach ($dir in @((Join-Path $toolkit 'CMake\bin'), (Join-Path $toolkit 'Ninja'))) {
        Copy-Item -Path (Join-Path $vcRuntime '*.dll') -Destination $dir
    }
} else {
    Write-Warning 'No Visual C++ redistributable folder found (Visual Studio or -VcRuntimeDirectory): players need the VC++ runtime installed.'
}

Step '6/8 Build workspace (runtime, aurora, lifeking project, dependencies, rules)'
Copy-Tree (Join-Path $WiiCompiled 'runtime') (Join-Path $workspace 'runtime') @((Join-Path $WiiCompiled 'runtime\build'))
Copy-Tree (Join-Path $WiiCompiled 'aurora-main') (Join-Path $workspace 'aurora-main') @(
    (Join-Path $WiiCompiled 'aurora-main\extern'), (Join-Path $WiiCompiled 'aurora-main\build'), (Join-Path $WiiCompiled 'aurora-main\.git'))
Remove-Item -LiteralPath (Join-Path $workspace 'aurora-main\.git') -Force -ErrorAction SilentlyContinue
# aurora's extern\CMakeLists.txt is needed; its fetched subfolders are not (Dependencies\ replaces them).
[IO.Directory]::CreateDirectory((Join-Path $workspace 'aurora-main\extern')) | Out-Null
Get-ChildItem -LiteralPath (Join-Path $WiiCompiled 'aurora-main\extern') -File |
    Copy-Item -Destination (Join-Path $workspace 'aurora-main\extern')
Copy-Tree (Join-Path $WiiCompiled 'projects\lifeking') (Join-Path $workspace 'projects\lifeking')
Copy-Item -LiteralPath (Join-Path $upstream 'NativeBuildFlags.ps1') -Destination $workspace
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'KingLifeBuild.ps1') -Destination $workspace
foreach ($name in $requiredDependencies) {
    Copy-Tree (Join-Path $dependencySources $name) (Join-Path $workspace "Dependencies\$name")
}
foreach ($license in @('LICENSE', 'THIRD-PARTY-NOTICES.md')) {
    $file = Join-Path $WiiCompiled $license
    if (Test-Path -LiteralPath $file) { Copy-Item -LiteralPath $file -Destination (Join-Path $workspace "WiiCompiled-$license") }
}
& python -I (Join-Path $repoRoot 'port\tools\export_launcher_rules.py') (Join-Path $workspace 'patch-rules.json')
if ($LASTEXITCODE -ne 0) { throw "export_launcher_rules.py failed ($LASTEXITCODE)." }

$staged = Get-RuntimeSourceFingerprint (Join-Path $workspace 'runtime') (Join-Path $workspace 'Dependencies')
$packaged = (Get-Content -LiteralPath (Join-Path $workspace 'Dependencies\native_prebuilt\provenance.json') -Raw | ConvertFrom-Json).RuntimeSourceFingerprint
if ($staged -ne $packaged) { throw "The staged runtime ($staged) does not match the precompiled runtime archive ($packaged)." }
# The player's build runs under Windows PowerShell 5.1: the precompiled package must pass its check there.
$gate = Join-Path $work 'prebuilt-gate.ps1'
@'
param([string]$Workspace, [string]$Toolkit)
$ErrorActionPreference = 'Stop'
. (Join-Path $Workspace 'NativeBuildFlags.ps1')
$p = Resolve-MkwNativePrebuiltDirectory (Join-Path $Workspace 'Dependencies') (Join-Path $Toolkit 'llvm-mingw\bin') `
    (Join-Path $Workspace 'aurora-main') (Join-Path $Workspace 'runtime\third_party')
if (-not $p) { exit 3 }
'@ | Set-Content -LiteralPath $gate -Encoding UTF8
& (Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe') -NoLogo -NoProfile -NonInteractive `
    -ExecutionPolicy Bypass -File $gate -Workspace $workspace -Toolkit $toolkit
if ($LASTEXITCODE -ne 0) { throw "Windows PowerShell rejects the staged precompiled package (exit $LASTEXITCODE)." }

Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'README.txt') -Destination $dist
# Texture pack builder (launcher: Texture packs > Build a texture pack). Scripts only: the kit and the
# model are downloaded on the player's PC when they start a build.
$texpack = Join-Path $dist 'texpack'
[IO.Directory]::CreateDirectory($texpack) | Out-Null
Get-ChildItem -LiteralPath (Join-Path $repoRoot 'port\tools\texpack') -File |
    Where-Object { $_.Extension -in '.py', '.ps1', '.md', '.txt' } | Copy-Item -Destination $texpack

Step '7/8 Checking that the package holds no game code or game data'
Test-PackageClean $dist

Remove-Item -LiteralPath $work -Recurse -Force
$bytes = (Get-ChildItem -LiteralPath $dist -Recurse -File | Measure-Object -Property Length -Sum).Sum
Step ("8/8 Package ready: {0} ({1:n0} MiB)" -f $dist, ($bytes / 1MB))
if ($Zip) {
    $zipPath = "$dist.zip"
    if (Test-Path -LiteralPath $zipPath) { Remove-Item -LiteralPath $zipPath -Force }
    & tar.exe -a -c -f $zipPath -C $distRoot "KingLife-$version"
    if ($LASTEXITCODE -ne 0) { throw "Zip failed ($LASTEXITCODE)." }
    Step ("Zip: {0} ({1:n0} MiB)" -f $zipPath, ((Get-Item -LiteralPath $zipPath).Length / 1MB))
}
