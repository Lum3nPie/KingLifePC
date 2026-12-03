# Translates the player's main.dol and compiles KingLife.exe on the player's PC (run by the launcher,
# Installer.cs GameBuilder). The package holds no game code: Assets\lifeking\main.dol is written into
# this workspace by the launcher from the player's own dump, and everything made from it stays here.
#
# Usage (Windows PowerShell 5.1 or pwsh):
#   KingLifeBuild.ps1 -Workspace <this folder> -Toolkit <package Toolkit> -Output <install folder> [-Jobs N]
# Progress for the launcher: "##stage <name> <end fraction>" lines, then Ninja's "[n/m]" lines.
# Modeled on WiiCompiled's Launcher/LocalBuild.ps1 (GPL-3.0); steps as in port/tools/build.ps1.
[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string]$Workspace,
    [Parameter(Mandatory)] [string]$Toolkit,
    [Parameter(Mandatory)] [string]$Output,
    [int]$Jobs = 0
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 3.0
# The launcher reads this output as UTF-8 (build.log).
try { [Console]::OutputEncoding = New-Object Text.UTF8Encoding($false) } catch { }

. (Join-Path $PSScriptRoot 'NativeBuildFlags.ps1')

function Write-Stage([string]$Name, [double]$End, [string]$Message) {
    Write-Host ('##stage {0} {1}' -f $Name, $End.ToString([Globalization.CultureInfo]::InvariantCulture))
    Write-Host "KINGLIFE: $Message"
}

$Workspace = Get-MkwBuildSafePath ([IO.Path]::GetFullPath($Workspace)) 'workspace' 'runtime\CMakeLists.txt'
$toolchain = Get-MkwBuildSafePath ([IO.Path]::GetFullPath($Toolkit)) 'toolchain' 'CMake\bin\cmake.exe'
$Output = [IO.Path]::GetFullPath($Output)
if ($Jobs -le 0) { $Jobs = [Environment]::ProcessorCount }

$translator = Join-Path $toolchain 'Translator\Translator.Cli.exe'
$cmake = Join-Path $toolchain 'CMake\bin\cmake.exe'
$ninja = Join-Path $toolchain 'Ninja\ninja.exe'
$toolchainBin = Join-Path $toolchain 'llvm-mingw\bin'
$cc = Join-Path $toolchainBin 'x86_64-w64-mingw32-clang.exe'
$cxx = Join-Path $toolchainBin 'x86_64-w64-mingw32-clang++.exe'
$windres = Join-Path $toolchainBin 'x86_64-w64-mingw32-windres.exe'
$project = Join-Path $Workspace 'projects\lifeking\recomp.yml'
$dol = Join-Path $Workspace 'Assets\lifeking\main.dol'
$generated = Join-Path $Workspace 'generated'
$metadata = Join-Path $generated 'base_translation_output.json'
$build = Join-Path $Workspace 'native-build'
$dependencies = Join-Path $Workspace 'Dependencies'

Write-Stage 'prepare' 0.02 'Checking the toolkit and the game program'
foreach ($required in @(
    @($translator, 'Bundled translator'), @($cmake, 'Bundled CMake'), @($ninja, 'Bundled Ninja'),
    @($cc, 'Bundled C compiler'), @($cxx, 'Bundled C++ compiler'), @($windres, 'Bundled resource compiler'),
    @($project, 'KingLife translation project'), @($dol, 'main.dol from the dump')
)) { Assert-File $required[0] $required[1] }

# The one main.dol the project was made for (WFCP PAL v1); the launcher checked the dump already.
$pinned = Select-String -LiteralPath $project -Pattern '^\s*sha256:\s*([0-9a-fA-F]{64})\s*$' | Select-Object -First 1
if ($null -eq $pinned) { throw "$project pins no main.dol SHA-256." }
$dolSha = Get-MkwFileSha256 $dol
if ($dolSha -ne $pinned.Matches[0].Groups[1].Value.ToLowerInvariant()) {
    throw "main.dol (sha256 $dolSha) is not the My Life as a King (WFCP PAL) program this build is made for."
}

# The precompiled runtime/aurora archives and the translated code must share one x86-64 level:
# v3 (AVX2, FMA...) when this CPU has it, else v2. The same probe as runtime/cmake/PlatformTests.cmake.
$oldPath = $env:PATH
$oldDotnet = $env:DOTNET_ROOT
try {
    $env:PATH = Get-MkwToolchainPath $toolchain
    Remove-Item Env:DOTNET_ROOT -ErrorAction SilentlyContinue

    $probeDir = Join-Path $Workspace 'cpu-probe'
    [IO.Directory]::CreateDirectory($probeDir) | Out-Null
    $probeSource = Join-Path $probeDir 'probe.c'
    $probeExe = Join-Path $probeDir 'probe.exe'
    @'
#include <cpuid.h>
int main(void) {
    unsigned a, b, c, d;
    if (__get_cpuid_max(0, 0) < 7 || __get_cpuid_max(0x80000000u, 0) < 0x80000001u) return 1;
    __cpuid_count(1, 0, a, b, c, d);
    const unsigned leaf1 = (1u << 0) | (1u << 9) | (1u << 12) | (1u << 13) | (1u << 19) | (1u << 20) |
        (1u << 22) | (1u << 23) | (1u << 26) | (1u << 27) | (1u << 28) | (1u << 29);
    if ((c & leaf1) != leaf1) return 1;
    __cpuid_count(7, 0, a, b, c, d);
    const unsigned leaf7 = (1u << 3) | (1u << 5) | (1u << 8);
    if ((b & leaf7) != leaf7) return 1;
    __cpuid_count(0x80000001u, 0, a, b, c, d);
    if ((c & 0x21u) != 0x21u) return 1;
    __asm__ __volatile__("xgetbv" : "=a"(a), "=d"(d) : "c"(0));
    return (a & 0x6u) == 0x6u ? 0 : 1;
}
'@ | Set-Content -LiteralPath $probeSource -Encoding ASCII
    $cpuProfile = 'v2'
    & $cc -O1 -march=x86-64 -o $probeExe $probeSource
    if ($LASTEXITCODE -eq 0 -and (Test-Path -LiteralPath $probeExe)) {
        & $probeExe
        if ($LASTEXITCODE -eq 0) { $cpuProfile = 'v3' }
    }
    Write-Host "KINGLIFE: x86-64 CPU profile $cpuProfile"

    # Concurrent clang runs on translated code: ~0.5 GiB each, after a 2 GiB reserve.
    $memoryGiB = [math]::Max(1, [math]::Floor((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB))
    $translatedJobs = [math]::Max(1, [math]::Min($Jobs, [math]::Floor(($memoryGiB - 2) / 0.5)))

    Push-Location $Workspace
    try {
        Write-Stage 'translate' 0.30 'Translating main.dol'
        [IO.Directory]::CreateDirectory($generated) | Out-Null
        Invoke-Checked $translator @('translate-recursive', '0x8000403C', '--project', $project,
            '--output-metadata', $metadata, '--threads', "$Jobs") 'Translating the game program' -LogPrefix 'KINGLIFE'
        Invoke-Checked $translator @('generate-data-init', '--project', $project) `
            'Generating the game data initialization' -LogPrefix 'KINGLIFE'
        Invoke-Checked $translator @('emit-native-index', '--project', $project,
            '--out', (Join-Path $Workspace 'projects\lifeking\native-index.json')) 'Indexing the natives' -LogPrefix 'KINGLIFE'
        Invoke-Checked $translator @('emit-build-shards', '--project', $project, '--base-metadata', $metadata,
            '--base-functions-dir', (Join-Path $generated 'functions'),
            '--native-source-dir', (Join-Path $Workspace 'projects\lifeking\native'),
            '--native-index', (Join-Path $Workspace 'projects\lifeking\native-index.json'),
            '--out', (Join-Path $generated 'build_shards')) 'Preparing the build shards' -LogPrefix 'KINGLIFE'

        Write-Stage 'configure' 0.34 'Configuring the build'
        if (Test-Path -LiteralPath $build) { Remove-Item -LiteralPath $build -Recurse -Force }
        $nativePrebuilt = Resolve-MkwNativePrebuiltDirectory $dependencies $toolchainBin `
            (Join-Path $Workspace 'aurora-main') (Join-Path $Workspace 'runtime\third_party')
        $configure = Get-MkwNativeConfigureArguments `
            -SourceDirectory (Join-Path $Workspace 'runtime') -BuildDirectory $build `
            -Ninja $ninja -CCompiler $cc -CxxCompiler $cxx -ResourceCompiler $windres `
            -DependenciesDirectory $dependencies -NativePrebuiltDirectory $nativePrebuilt `
            -AdditionalArguments @("-DMKW_TRANSLATED_COMPILE_JOBS=$translatedJobs", "-DMKW_X86_CPU_PROFILE=$cpuProfile")
        Invoke-Checked $cmake $configure 'Configuring the native build' -LogPrefix 'KINGLIFE'

        Write-Stage 'compile' 0.97 'Compiling KingLife.exe'
        Invoke-Checked $cmake @('--build', $build, '--target', 'WiiCompiled', '--parallel', "$Jobs") `
            'Compiling KingLife.exe' -LogPrefix 'KINGLIFE'

        Write-Stage 'copy' 1.0 'Copying KingLife.exe and its libraries'
        $exe = Join-Path $build 'KingLife.exe'
        Assert-File $exe 'Compiled KingLife.exe'
        [IO.Directory]::CreateDirectory($Output) | Out-Null
        Copy-Item -LiteralPath $exe -Destination $Output -Force
        foreach ($name in @('dxcompiler.dll','dxil.dll','libc++.dll','libpng16.dll','libunwind.dll','libz.dll',
                'libzlib1.dll','SDL3.dll','sqlite3.dll','webgpu_dawn.dll','z.dll','noshaders.zip','dsp_coef.bin',
                'initial_pipeline_cache.db')) {
            $file = Join-Path $build $name
            if (Test-Path -LiteralPath $file -PathType Leaf) { Copy-Item -LiteralPath $file -Destination $Output -Force }
        }
        $redist = Join-Path $toolchain 'Redist'
        if (Test-Path -LiteralPath $redist -PathType Container) {
            Get-ChildItem -LiteralPath $redist -Filter '*.dll' -File | Copy-Item -Destination $Output -Force
        }
        foreach ($name in @('config', 'wii_bootstrap')) {
            $directory = Join-Path $build $name
            if (Test-Path -LiteralPath $directory -PathType Container) {
                $destination = Join-Path $Output $name
                if (Test-Path -LiteralPath $destination) { Remove-Item -LiteralPath $destination -Recurse -Force }
                Copy-Item -LiteralPath $directory -Destination $destination -Recurse
            }
        }
        $compilerSha = Get-MkwFileSha256 (Join-Path $toolchainBin 'clang-22.exe')
        [ordered]@{
            SchemaVersion = 1; Product = 'KingLife'; BuiltUtc = [DateTime]::UtcNow.ToString('O')
            DolSha256 = $dolSha; CpuProfile = $cpuProfile; PrecompiledLibraries = -not [string]::IsNullOrEmpty($nativePrebuilt)
            Compiler = "llvm-mingw clang-22 sha256:$compilerSha"
        } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $Output 'local-build.json') -Encoding UTF8
        Write-Host "KINGLIFE: built $Output\KingLife.exe"
    } finally { Pop-Location }
} finally {
    $env:PATH = $oldPath
    if ($null -ne $oldDotnet) { $env:DOTNET_ROOT = $oldDotnet }
}
