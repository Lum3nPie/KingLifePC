using System.Text.Json;

namespace KingLife.Launcher.Core;

/// <summary>
/// Makes the patched archives of KingLife (60 FPS timers, Options menu, mouse in the menus...) from the
/// player's own contents. The rules come from patch-rules.json, which port/tools/export_launcher_rules.py
/// writes from make_fps60_scripts.py, so the launcher applies exactly the same patch as the dev build.
/// </summary>
internal sealed class ScriptPatcher
{
    private sealed record SameLengthRule(byte[] Pattern, byte[] Replacement, int Count, string What);
    private sealed record SizedRule(byte[] Pattern, byte[] Replacement, int Count, string What, string Script);
    private sealed record ClassRule(byte[] Start, byte[] End, byte[] Replacement, int Count, string What, string Script);

    private readonly List<SameLengthRule> _rules = new();
    private readonly List<SizedRule> _sized = new();
    private readonly List<ClassRule> _classes = new();

    public ScriptPatcher(string rulesJsonPath)
    {
        using var doc = JsonDocument.Parse(File.ReadAllBytes(rulesJsonPath));
        var root = doc.RootElement;
        static byte[] B(JsonElement e, string name) => Convert.FromBase64String(e.GetProperty(name).GetString()!);
        foreach (var r in root.GetProperty("rules").EnumerateArray())
            _rules.Add(new(B(r, "pattern"), B(r, "replacement"), r.GetProperty("count").GetInt32(), r.GetProperty("what").GetString()!));
        foreach (var r in root.GetProperty("sized_rules").EnumerateArray())
            _sized.Add(new(B(r, "pattern"), B(r, "replacement"), r.GetProperty("count").GetInt32(), r.GetProperty("what").GetString()!,
                r.GetProperty("script").GetString()!));
        foreach (var r in root.GetProperty("class_rules").EnumerateArray())
            _classes.Add(new(B(r, "start"), B(r, "end"), B(r, "replacement"), r.GetProperty("count").GetInt32(), r.GetProperty("what").GetString()!,
                r.GetProperty("script").GetString()!));
        foreach (var r in _rules)
            if (r.Pattern.Length != r.Replacement.Length) throw new InvalidDataException("same-length rule with another length: " + r.What);
    }

    private static List<int> FindAll(byte[] data, byte[] pattern)
    {
        var hits = new List<int>();
        var span = data.AsSpan();
        int at = 0;
        while (at <= data.Length - pattern.Length)
        {
            int i = span[at..].IndexOf(pattern);
            if (i < 0) break;
            hits.Add(at + i);
            at += i + pattern.Length; // re.finditer: matches do not overlap
        }
        return hits;
    }

    private static bool Contains(byte[] data, byte[] pattern) => data.AsSpan().IndexOf(pattern) >= 0;

    private static byte[] ReplaceAll(byte[] data, byte[] pattern, byte[] replacement)
    {
        var hits = FindAll(data, pattern);
        if (hits.Count == 0) return data;
        using var output = new MemoryStream(data.Length + hits.Count * Math.Max(0, replacement.Length - pattern.Length));
        int last = 0;
        foreach (var hit in hits)
        {
            output.Write(data, last, hit - last);
            output.Write(replacement);
            last = hit + pattern.Length;
        }
        output.Write(data, last, data.Length - last);
        return output.ToArray();
    }

    private void PatchSameLength(byte[] data, string label)
    {
        foreach (var rule in _rules)
        {
            var hits = FindAll(data, rule.Pattern);
            if (hits.Count != rule.Count) throw new InvalidDataException($"{label}: {rule.What}: {hits.Count} matches, {rule.Count} expected");
            foreach (var at in hits) rule.Replacement.CopyTo(data, at);
        }
    }

    private bool HasClassRule(byte[] text) =>
        _classes.Any(r => Contains(text, r.Start)) || _sized.Any(r => Contains(text, r.Pattern));

    private byte[] PatchClasses(byte[] text, string label)
    {
        foreach (var rule in _sized)
        {
            if (!label.Contains(rule.Script, StringComparison.Ordinal)) continue;
            int hits = FindAll(text, rule.Pattern).Count;
            if (hits != rule.Count) throw new InvalidDataException($"{label}: {rule.What}: {hits} matches, {rule.Count} expected");
            text = ReplaceAll(text, rule.Pattern, rule.Replacement);
        }
        foreach (var rule in _classes)
        {
            if (!label.Contains(rule.Script, StringComparison.Ordinal)) continue;
            var hits = FindAll(text, rule.Start);
            if (hits.Count != rule.Count) throw new InvalidDataException($"{label}: {rule.What}: {hits.Count} matches, {rule.Count} expected");
            for (int h = hits.Count - 1; h >= 0; h--)
            {
                int at = hits[h];
                int stop = text.AsSpan(at).IndexOf(rule.End);
                if (stop < 0) throw new InvalidDataException($"{label}: {rule.What}: end of class not found");
                stop += at;
                text = [.. text.AsSpan(0, at), .. rule.Replacement, .. text.AsSpan(stop)];
            }
        }
        return text;
    }

    /// <summary>The patched copy of content 2 (the game's data archive with its scripts).</summary>
    public byte[] PatchGameArchive(byte[] content2)
    {
        var data = (byte[])content2.Clone();
        PatchSameLength(data, "00000002.app");
        var replace = new Dictionary<string, byte[]>();
        foreach (var (path, blob) in U8.Files(data))
            if (path.Contains("/script/") && path.EndsWith(".nut", StringComparison.Ordinal) && HasClassRule(blob))
                replace[path] = PatchClasses(blob, path);
        return replace.Count > 0 ? U8.Rebuild(data, replace) : data;
    }

    /// <summary>The patched copy of one DLC content, or null when it holds none of the patched scripts.</summary>
    public byte[]? PatchDlcContent(string appName, byte[] content)
    {
        if (!U8.IsU8(content)) return null;
        var replace = new Dictionary<string, byte[]>();
        foreach (var (path, blob) in U8.Files(content))
        {
            if (!path.Contains("/script/") || !(path.EndsWith(".nut", StringComparison.Ordinal) || path.EndsWith(".nut.press", StringComparison.Ordinal)))
                continue;
            bool packed = blob.Length > 0 && blob[0] == 0x11;
            var text = packed ? Lz11.Decompress(blob) : blob;
            bool sameLength = _rules.Any(r => Contains(text, r.Pattern));
            if (!sameLength && !HasClassRule(text)) continue;
            if (sameLength) PatchSameLength(text, appName + path);
            if (HasClassRule(text)) text = PatchClasses(text, appName + path);
            replace[path] = packed ? Lz11.Compress(text) : text;
        }
        return replace.Count > 0 ? U8.Rebuild(content, replace) : null;
    }
}
