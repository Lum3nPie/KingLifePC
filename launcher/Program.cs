using KingLife.Launcher.Core;
using KingLife.Launcher.Ui;

namespace KingLife.Launcher;

internal static class Program
{
    [STAThread]
    private static int Main(string[] args)
    {
        if (args.Length > 0 && args[0] == "--install") return HeadlessInstall(args);
        ApplicationConfiguration.Initialize();
        Application.Run(new MainForm());
        return 0;
    }

    /// <summary>
    /// Test install without the window (maintainer use):
    /// "KingLife Launcher.exe" --install &lt;dump&gt; &lt;folder&gt; [--dlc &lt;dlc dump&gt;] [--log &lt;file&gt;]
    /// Exit code 0 on success; progress and errors go to the log file (default: install-test.log here).
    /// </summary>
    private static int HeadlessInstall(string[] args)
    {
        string? Arg(string name)
        {
            int i = Array.IndexOf(args, name);
            return i >= 0 && i + 1 < args.Length ? args[i + 1] : null;
        }
        var logPath = Arg("--log") ?? Path.Combine(AppContext.BaseDirectory, "install-test.log");
        using var log = new StreamWriter(logPath, false) { AutoFlush = true };
        try
        {
            if (args.Length < 3) throw new ArgumentException("usage: --install <dump> <folder> [--dlc <dlc>] [--log <file>]");
            var package = PackageLayout.FromLauncher() ?? throw new InvalidOperationException("no package next to the launcher");
            log.WriteLine($"checking {args[1]}");
            var game = TitleDump.Load(args[1], DumpKind.Game);
            log.WriteLine($"game OK, {game.Contents.Count} contents");
            TitleDump? dlc = null;
            if (Arg("--dlc") is { } dlcPath)
            {
                dlc = TitleDump.Load(dlcPath, DumpKind.Dlc);
                log.WriteLine($"DLC OK, {dlc.Contents.Count} contents");
            }
            if (!Installer.IsUsableFolder(args[2])) throw new InvalidOperationException("folder not empty: " + args[2]);
            var last = "";
            var progress = new SyncProgress(p =>
            {
                var line = $"{p.Fraction:P0} {p.StepKey} {p.Detail}";
                if (line != last) log.WriteLine(line);
                last = line;
            });
            Installer.InstallAsync(new InstallRequest
            {
                Game = game, Dlc = dlc, Target = new InstallLayout(args[2]), Package = package,
            }, progress, CancellationToken.None).GetAwaiter().GetResult();
            log.WriteLine("installed");
            return 0;
        }
        catch (UserFacingException e)
        {
            Strings.Language = "en";
            log.WriteLine("ERROR " + Strings.T(e.Key, e.Args));
            return 1;
        }
        catch (Exception e)
        {
            log.WriteLine("ERROR " + e);
            return 1;
        }
    }

    private sealed class SyncProgress(Action<InstallProgress> report) : IProgress<InstallProgress>
    {
        private readonly object _gate = new();
        public void Report(InstallProgress value) { lock (_gate) report(value); }
    }
}
