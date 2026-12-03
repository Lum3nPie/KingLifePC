using System.Globalization;
using System.Text;

namespace KingLife.Launcher.Core;

/// <summary>
/// Reads and changes keys of the game's Config.toml (UserData of the installation) without touching
/// the rest of the file: one "key = value" line per setting, under its [section].
/// </summary>
internal sealed class ConfigFile
{
    private readonly string _path;
    private readonly List<string> _lines;

    public ConfigFile(string path)
    {
        _path = path;
        _lines = File.Exists(path) ? File.ReadAllLines(path).ToList() : new List<string>();
    }

    private static string? SectionOf(string line)
    {
        var t = line.Trim();
        return t.StartsWith('[') && t.EndsWith(']') && !t.StartsWith("[[") ? t[1..^1].Trim() : null;
    }

    private (int Index, string Value)? Find(string section, string key)
    {
        string? current = null;
        for (int i = 0; i < _lines.Count; i++)
        {
            var s = SectionOf(_lines[i]);
            if (s is not null) { current = s; continue; }
            if (current != section) continue;
            var t = _lines[i].Trim();
            if (t.StartsWith('#')) continue;
            int eq = t.IndexOf('=');
            if (eq <= 0 || t[..eq].Trim() != key) continue;
            var value = t[(eq + 1)..].Trim();
            int hash = value.StartsWith('"') ? value.IndexOf('#', value.IndexOf('"', 1) + 1) : value.IndexOf('#');
            if (hash > 0) value = value[..hash].Trim();
            return (i, value);
        }
        return null;
    }

    public string? GetRaw(string section, string key) => Find(section, key)?.Value;

    public string? GetString(string section, string key)
    {
        var raw = GetRaw(section, key);
        return raw is not null && raw.Length >= 2 && raw[0] == '"' && raw[^1] == '"' ? raw[1..^1] : raw;
    }

    public bool? GetBool(string section, string key) => GetRaw(section, key) switch { "true" => true, "false" => false, _ => null };

    public double? GetNumber(string section, string key) =>
        double.TryParse(GetRaw(section, key), NumberStyles.Float, CultureInfo.InvariantCulture, out var v) ? v : null;

    public void SetRaw(string section, string key, string value)
    {
        var found = Find(section, key);
        var line = $"{key} = {value}";
        if (found is { } f)
        {
            _lines[f.Index] = line;
            return;
        }
        for (int i = 0; i < _lines.Count; i++)
        {
            if (SectionOf(_lines[i]) != section) continue;
            int insert = i + 1;
            while (insert < _lines.Count && SectionOf(_lines[insert]) is null) insert++;
            while (insert > i + 1 && string.IsNullOrWhiteSpace(_lines[insert - 1])) insert--;
            _lines.Insert(insert, line);
            return;
        }
        if (_lines.Count > 0 && !string.IsNullOrWhiteSpace(_lines[^1])) _lines.Add("");
        _lines.Add($"[{section}]");
        _lines.Add(line);
    }

    public void SetString(string section, string key, string value) =>
        SetRaw(section, key, "\"" + value.Replace("\\", "\\\\").Replace("\"", "\\\"") + "\"");

    public void SetBool(string section, string key, bool value) => SetRaw(section, key, value ? "true" : "false");

    public void SetNumber(string section, string key, double value) =>
        SetRaw(section, key, value == Math.Floor(value) && Math.Abs(value) < 1e9
            ? ((long)value).ToString(CultureInfo.InvariantCulture)
            : value.ToString("0.0##", CultureInfo.InvariantCulture));

    public void Save()
    {
        Directory.CreateDirectory(Path.GetDirectoryName(_path)!);
        File.WriteAllText(_path, string.Join("\n", _lines) + "\n", new UTF8Encoding(false));
    }

    /// <summary>The first Config.toml of an installation: the game data next to it, English text.</summary>
    public static void WriteInitial(string path)
    {
        var text = """
            # KingLife settings. The launcher (Settings) and the game (F10, Options) change this file.

            [video]
            widescreen = true
            display_mode = "windowed"
            graphics_api = "auto"
            frame_interpolation_fps = 0
            vsync = false
            show_fps = false

            [console]
            # KingLife 1.0: English only.
            language = "english"

            [audio]
            volume = 1.0
            music_volume = 1.0

            [network]
            enabled = false

            [discord]
            enabled = false

            [paths]
            # Relative to this file: the game data of this installation.
            dvd_root = "../lifeking-data/DATA"
            """;
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        File.WriteAllText(path, text.Replace("\r\n", "\n") + "\n", new UTF8Encoding(false));
    }
}
