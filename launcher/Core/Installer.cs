using System.Diagnostics;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace KingLife.Launcher.Core;

/// <summary>One progress report: 0..1, and the key of a text of Ui.Strings for the current step.</summary>
internal readonly record struct InstallProgress(double Fraction, string StepKey, string? Detail = null);

internal sealed class InstallRequest
{
    public required TitleDump Game { get; init; }
    public TitleDump? Dlc { get; init; }
    public required InstallLayout Target { get; init; }
    public required PackageLayout Package { get; init; }
    public bool DesktopShortcut { get; init; }
}

internal static class Installer
{
    public const string Version = "1.2";

    // Contents 2 to 8 are U8 archives whose files make the game's DVD tree (the game also opens content
    // 2 through ES for its scripts). On a name used twice, the first archive wins (as in the dev setup).
    private static readonly int[] DvdArchives = { 2, 3, 4, 5, 6, 7, 8 };

    public static async Task InstallAsync(InstallRequest request, IProgress<InstallProgress> progress, CancellationToken cancel)
    {
        var target = request.Target;
        Directory.CreateDirectory(target.Root);
        File.WriteAllText(target.PortableMarker, "KingLife portable installation: settings and saves are in UserData.\n");

        progress.Report(new(0.02, "step_data"));
        await Task.Run(() => WriteGameData(request.Game, target), cancel);
        cancel.ThrowIfCancellationRequested();

        progress.Report(new(0.08, "step_build"));
        await GameBuilder.BuildAsync(request.Package, target, request.Game.Contents[Pins.DolContentIndex],
            new Progress<InstallProgress>(p => progress.Report(p with { Fraction = 0.08 + 0.80 * p.Fraction })), cancel);

        progress.Report(new(0.90, "step_patch"));
        File.Copy(request.Package.PatchRules, target.PatchRules, true);
        await Task.Run(() => WritePatchedGameArchive(request.Game, target), cancel);

        if (request.Dlc is not null)
        {
            progress.Report(new(0.94, "step_dlc"));
            await Task.Run(() => InstallDlc(request.Dlc, target), cancel);
        }

        progress.Report(new(0.97, "step_finish"));
        if (File.Exists(target.ConfigFile))
        {
            var config = new ConfigFile(target.ConfigFile);
            config.SetString("paths", "dvd_root", "../lifeking-data/DATA");
            config.SetString("console", "language", "english");
            config.Save();
        }
        else
        {
            ConfigFile.WriteInitial(target.ConfigFile);
        }
        CopyLauncher(target);
        File.WriteAllText(target.InstallInfo, JsonSerializer.Serialize(new { version = Version, installed = DateTime.Now.ToString("s") }));
        if (request.DesktopShortcut) Shortcuts.CreateDesktopShortcut(target);
        progress.Report(new(1.0, "step_done"));
    }

    private static void WriteGameData(TitleDump game, InstallLayout target)
    {
        if (Directory.Exists(target.DataRoot))
        {
            foreach (var dir in new[] { target.DvdRoot, target.Contents })
                if (Directory.Exists(dir)) Directory.Delete(dir, true);
        }
        Directory.CreateDirectory(target.Contents);
        foreach (var (index, data) in game.Contents)
        {
            if (index == Pins.DolContentIndex) continue; // the program: translated and compiled, not read as data
            File.WriteAllBytes(Path.Combine(target.Contents, $"{index:x8}.app"), data);
        }

        var files = Path.Combine(target.DvdRoot, "files");
        var written = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var index in DvdArchives)
        {
            var archive = game.Contents[index];
            if (!U8.IsU8(archive)) continue;
            foreach (var (path, blob) in U8.Files(archive))
            {
                var clean = U8.CleanPath(path);
                if (clean.Length == 0 || !written.Add(clean)) continue;
                var output = Path.Combine(files, clean.Replace('/', Path.DirectorySeparatorChar));
                Directory.CreateDirectory(Path.GetDirectoryName(output)!);
                File.WriteAllBytes(output, blob);
            }
        }

        // The minimal disc header the runtime's DVD layer wants (game id, Wii magic, title; empty FST).
        var sys = Path.Combine(target.DvdRoot, "sys");
        Directory.CreateDirectory(sys);
        var boot = new byte[0x440];
        Encoding.ASCII.GetBytes("WFCPGD").CopyTo(boot, 0);
        new byte[] { 0x5D, 0x1C, 0x9E, 0xA3 }.CopyTo(boot, 0x18);
        Encoding.ASCII.GetBytes("My Life as a King").CopyTo(boot, 0x20);
        File.WriteAllBytes(Path.Combine(sys, "boot.bin"), boot);
        File.WriteAllBytes(Path.Combine(sys, "bi2.bin"), new byte[0x2000]);
        File.WriteAllBytes(Path.Combine(sys, "fst.bin"), new byte[] { 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0 });
    }

    private static void WritePatchedGameArchive(TitleDump game, InstallLayout target)
    {
        var patcher = new ScriptPatcher(target.PatchRules);
        Directory.CreateDirectory(target.Mod60Contents);
        File.WriteAllBytes(Path.Combine(target.Mod60Contents, "00000002.app"), patcher.PatchGameArchive(game.Contents[2]));
    }

    /// <summary>Installs (or replaces) the add-on content and makes its patched copies.</summary>
    public static void InstallDlc(TitleDump dlc, InstallLayout target)
    {
        var patcher = new ScriptPatcher(target.PatchRules);
        RemoveDlc(target);
        Directory.CreateDirectory(target.Dlc);
        Directory.CreateDirectory(target.Mod60Dlc);
        foreach (var (index, data) in dlc.Contents)
        {
            var name = $"{index:x8}.app";
            File.WriteAllBytes(Path.Combine(target.Dlc, name), data);
            var patched = patcher.PatchDlcContent(name, data);
            if (patched is not null) File.WriteAllBytes(Path.Combine(target.Mod60Dlc, name), patched);
        }
        var idName = Pins.DlcTitleId.ToString("x16");
        File.WriteAllBytes(Path.Combine(target.Dlc, idName + ".tmd"), dlc.Tmd.Raw);
        if (dlc.Ticket is not null) File.WriteAllBytes(Path.Combine(target.Dlc, idName + ".tik"), dlc.Ticket);
    }

    public static void RemoveDlc(InstallLayout target)
    {
        if (Directory.Exists(target.Dlc)) Directory.Delete(target.Dlc, true);
        if (Directory.Exists(target.Mod60Dlc)) Directory.Delete(target.Mod60Dlc, true);
    }

    private static void CopyLauncher(InstallLayout target)
    {
        var self = Environment.ProcessPath;
        if (self is null || string.Equals(Path.GetFullPath(self), target.LauncherExe, StringComparison.OrdinalIgnoreCase)) return;
        File.Copy(self, target.LauncherExe, true);
        // The texture pack builder (texpack\texpack.ps1 + Python scripts) goes with the launcher.
        var texpack = Path.Combine(Path.GetDirectoryName(self)!, "texpack");
        if (Directory.Exists(texpack)) GameBuilder.CopyDirectory(texpack, Path.Combine(target.Root, "texpack"));
    }

    /// <summary>True when the folder can take an installation: missing, empty, or a KingLife installation.</summary>
    public static bool IsUsableFolder(string folder)
    {
        if (!Directory.Exists(folder)) return true;
        if (!Directory.EnumerateFileSystemEntries(folder).Any()) return true;
        return File.Exists(new InstallLayout(folder).InstallInfo);
    }
}

/// <summary>Runs the package's KingLifeBuild.ps1: translate the player's main.dol and compile KingLife.exe.</summary>
internal static class GameBuilder
{
    private static readonly Regex NinjaStep = new(@"^\[(\d+)/(\d+)\]", RegexOptions.Compiled);
    private static readonly Regex StageLine = new(@"^##stage (\S+) ([0-9.]+)", RegexOptions.Compiled);

    public static async Task BuildAsync(PackageLayout package, InstallLayout target, byte[] dol,
        IProgress<InstallProgress> progress, CancellationToken cancel)
    {
        var work = target.BuildWork;
        if (Directory.Exists(work)) Directory.Delete(work, true);
        await Task.Run(() => CopyDirectory(package.Workspace, work), cancel);
        var dolPath = Path.Combine(work, "Assets", "lifeking", "main.dol");
        Directory.CreateDirectory(Path.GetDirectoryName(dolPath)!);
        await File.WriteAllBytesAsync(dolPath, dol, cancel);

        var psi = new ProcessStartInfo
        {
            FileName = "powershell.exe",
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            StandardOutputEncoding = Encoding.UTF8,
            StandardErrorEncoding = Encoding.UTF8,
            WorkingDirectory = work,
        };
        // A PowerShell 7 parent leaves its module path in the environment; Windows PowerShell would then
        // fail to load its own modules (Get-FileHash, Get-CimInstance...). Let it rebuild its default.
        psi.Environment.Remove("PSModulePath");
        foreach (var a in new[] { "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                     "-File", Path.Combine(work, "KingLifeBuild.ps1"), "-Workspace", work, "-Toolkit", package.Toolkit,
                     "-Output", target.Root, "-Jobs", Environment.ProcessorCount.ToString() })
            psi.ArgumentList.Add(a);

        using var log = new StreamWriter(target.BuildLog, false, new UTF8Encoding(false)) { AutoFlush = true };
        using var process = new Process { StartInfo = psi, EnableRaisingEvents = true };
        double stageStart = 0, stageEnd = 0;
        string stageKey = "step_build";
        var gate = new object();
        void OnLine(string? line)
        {
            if (line is null) return;
            lock (gate)
            {
                log.WriteLine(line);
                var stage = StageLine.Match(line);
                if (stage.Success)
                {
                    stageStart = stageEnd;
                    stageEnd = double.Parse(stage.Groups[2].Value, System.Globalization.CultureInfo.InvariantCulture);
                    stageKey = "build_" + stage.Groups[1].Value;
                    progress.Report(new(stageStart, stageKey));
                    return;
                }
                var step = NinjaStep.Match(line);
                if (step.Success)
                {
                    double done = double.Parse(step.Groups[1].Value) / Math.Max(1, double.Parse(step.Groups[2].Value));
                    progress.Report(new(stageStart + (stageEnd - stageStart) * done, stageKey,
                        $"{step.Groups[1].Value}/{step.Groups[2].Value}"));
                }
            }
        }
        process.OutputDataReceived += (_, e) => OnLine(e.Data);
        process.ErrorDataReceived += (_, e) => OnLine(e.Data);
        process.Start();
        process.BeginOutputReadLine();
        process.BeginErrorReadLine();
        try
        {
            await process.WaitForExitAsync(cancel);
        }
        catch (OperationCanceledException)
        {
            try { process.Kill(true); } catch { }
            throw;
        }
        process.WaitForExit();
        if (process.ExitCode != 0) throw new UserFacingException("err_build_failed", target.BuildLog);
        if (!File.Exists(target.GameExe)) throw new UserFacingException("err_build_failed", target.BuildLog);
        try { Directory.Delete(work, true); } catch { /* the build folder is large but harmless; next install removes it */ }
    }

    internal static void CopyDirectory(string source, string destination)
    {
        foreach (var dir in Directory.EnumerateDirectories(source, "*", SearchOption.AllDirectories))
            Directory.CreateDirectory(Path.Combine(destination, Path.GetRelativePath(source, dir)));
        Directory.CreateDirectory(destination);
        foreach (var file in Directory.EnumerateFiles(source, "*", SearchOption.AllDirectories))
            File.Copy(file, Path.Combine(destination, Path.GetRelativePath(source, file)), true);
    }
}

internal static class Shortcuts
{
    public static void CreateDesktopShortcut(InstallLayout target)
    {
        try
        {
            var desktop = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
            var type = Type.GetTypeFromProgID("WScript.Shell");
            if (type is null) return;
            dynamic shell = Activator.CreateInstance(type)!;
            dynamic link = shell.CreateShortcut(Path.Combine(desktop, "KingLife.lnk"));
            link.TargetPath = target.LauncherExe;
            link.WorkingDirectory = target.Root;
            link.IconLocation = target.GameExe + ",0";
            link.Description = "KingLife";
            link.Save();
        }
        catch
        {
            // A missing shortcut is not worth failing the installation for.
        }
    }
}
