namespace KingLife.Launcher.Core;

/// <summary>Where everything goes in an installation (one folder, portable: settings and saves stay in it).</summary>
internal sealed class InstallLayout
{
    public string Root { get; }
    public InstallLayout(string root) => Root = Path.GetFullPath(root);

    public string GameExe => Path.Combine(Root, "KingLife.exe");
    public string LauncherExe => Path.Combine(Root, "KingLife Launcher.exe");
    public string PortableMarker => Path.Combine(Root, "portable.txt");
    public string UserData => Path.Combine(Root, "UserData");
    public string ConfigFile => Path.Combine(UserData, "Config.toml");
    public string DataRoot => Path.Combine(Root, "lifeking-data");
    public string DvdRoot => Path.Combine(DataRoot, "DATA");
    public string Contents => Path.Combine(DataRoot, "content");
    public string Dlc => Path.Combine(DataRoot, "dlc");
    public string Mod60 => Path.Combine(Root, "lifeking-mod60");
    public string Mod60Contents => Path.Combine(Mod60, "content");
    public string Mod60Dlc => Path.Combine(Mod60, "dlc");
    public string PatchRules => Path.Combine(Root, "patch-rules.json");
    public string InstallInfo => Path.Combine(Root, "kinglife-install.json");
    public string BuildWork => Path.Combine(Root, "_build");
    public string BuildLog => Path.Combine(Root, "build.log");

    public bool IsInstalled => File.Exists(GameExe) && File.Exists(InstallInfo) && Directory.Exists(DvdRoot);

    public int DlcCount => Directory.Exists(Dlc) ? Directory.GetFiles(Dlc, "*.app").Length : 0;
}

/// <summary>The extracted launcher package: the launcher, the build toolkit and the KingLife sources.</summary>
internal sealed class PackageLayout
{
    public string Root { get; }
    public PackageLayout(string root) => Root = Path.GetFullPath(root);

    public string Toolkit => Path.Combine(Root, "Toolkit");
    public string Workspace => Path.Combine(Root, "BuildWorkspace");
    public string BuildScript => Path.Combine(Workspace, "KingLifeBuild.ps1");
    public string PatchRules => Path.Combine(Workspace, "patch-rules.json");

    public bool IsComplete => Directory.Exists(Toolkit) && File.Exists(BuildScript) && File.Exists(PatchRules);

    public static PackageLayout? FromLauncher()
    {
        var dir = AppContext.BaseDirectory;
        var package = new PackageLayout(dir);
        return package.IsComplete ? package : null;
    }
}
