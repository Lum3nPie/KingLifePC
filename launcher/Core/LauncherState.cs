using System.Diagnostics;
using System.Text.Json;

namespace KingLife.Launcher.Core;

/// <summary>What the launcher remembers between runs: the installation folder and its own language.</summary>
internal sealed class LauncherState
{
    public string? InstallDir { get; set; }
    public string? Language { get; set; }

    private static string FilePath => Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "KingLife", "launcher.json");

    public static LauncherState Load()
    {
        try
        {
            if (File.Exists(FilePath)) return JsonSerializer.Deserialize<LauncherState>(File.ReadAllText(FilePath)) ?? new();
        }
        catch { }
        return new();
    }

    public void Save()
    {
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(FilePath)!);
            File.WriteAllText(FilePath, JsonSerializer.Serialize(this, new JsonSerializerOptions { WriteIndented = true }));
        }
        catch { }
    }

    /// <summary>The installation to show: the folder of this launcher when it is one, else the remembered one.</summary>
    public InstallLayout? FindInstallation()
    {
        var here = new InstallLayout(AppContext.BaseDirectory);
        if (here.IsInstalled) return here;
        if (!string.IsNullOrEmpty(InstallDir))
        {
            var remembered = new InstallLayout(InstallDir);
            if (remembered.IsInstalled) return remembered;
        }
        return null;
    }
}

internal static class GameLauncher
{
    public static bool IsRunning() => Process.GetProcessesByName("KingLife").Length > 0;

    public static void Start(InstallLayout layout)
    {
        Process.Start(new ProcessStartInfo
        {
            FileName = layout.GameExe,
            WorkingDirectory = layout.Root,
            UseShellExecute = false,
        });
    }
}
