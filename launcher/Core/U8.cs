using System.Buffers.Binary;
using System.Text;

namespace KingLife.Launcher.Core;

/// <summary>
/// U8 archives (the WiiWare contents of this game). Port of port/tools/u8pack.py and u8extract.py:
/// read the files, write them out, or rebuild the archive with some files replaced (the node and name
/// tables stay as they are; data is laid out again in the original order with 0x20 alignment).
/// </summary>
internal static class U8
{
    private const uint Magic = 0x55AA382D;

    private readonly record struct Node(int Index, string Path, int Offset, int Size);

    public static bool IsU8(ReadOnlySpan<byte> data) => data.Length >= 4 && BinaryPrimitives.ReadUInt32BigEndian(data) == Magic;

    private static List<Node> Nodes(byte[] data)
    {
        if (!IsU8(data)) throw new InvalidDataException("not a U8 archive");
        int root = (int)BinaryPrimitives.ReadUInt32BigEndian(data.AsSpan(4));
        int total = (int)BinaryPrimitives.ReadUInt32BigEndian(data.AsSpan(root + 8));
        int strings = root + total * 12;
        string NameAt(int off)
        {
            int start = strings + off;
            int end = Array.IndexOf(data, (byte)0, start);
            return Encoding.Latin1.GetString(data, start, end - start);
        }
        var nodes = new List<Node>();
        var stack = new Stack<(string Path, int End)>();
        stack.Push(("", total));
        for (int i = 1; i < total; i++)
        {
            while (stack.Count > 0 && i >= stack.Peek().End) stack.Pop();
            var at = data.AsSpan(root + i * 12);
            uint kindName = BinaryPrimitives.ReadUInt32BigEndian(at);
            int a = (int)BinaryPrimitives.ReadUInt32BigEndian(at[4..]);
            int b = (int)BinaryPrimitives.ReadUInt32BigEndian(at[8..]);
            string path = stack.Peek().Path + "/" + NameAt((int)(kindName & 0xFFFFFF));
            if (kindName >> 24 == 1) stack.Push((path, b));
            else nodes.Add(new Node(i, path, a, b));
        }
        return nodes;
    }

    /// <summary>Files by archive path ("/./script/x.nut", as u8pack.py names them).</summary>
    public static Dictionary<string, byte[]> Files(byte[] data) =>
        Nodes(data).ToDictionary(n => n.Path, n => data.AsSpan(n.Offset, n.Size).ToArray());

    /// <summary>The path without its root and "." parts: "/./a/b" -> "a/b".</summary>
    public static string CleanPath(string path) =>
        string.Join('/', path.Split('/').Where(p => p.Length > 0 && p != "."));

    public static byte[] Rebuild(byte[] data, IReadOnlyDictionary<string, byte[]> replace)
    {
        int root = (int)BinaryPrimitives.ReadUInt32BigEndian(data.AsSpan(4));
        int dataOff = (int)BinaryPrimitives.ReadUInt32BigEndian(data.AsSpan(12));
        var entries = Nodes(data).OrderBy(n => n.Offset).ThenBy(n => n.Index).ToList();
        var missing = replace.Keys.Except(entries.Select(e => e.Path)).ToList();
        if (missing.Count > 0) throw new KeyNotFoundException("not in the archive: " + string.Join(", ", missing));
        using var output = new MemoryStream();
        output.Write(data, 0, dataOff);
        var buffer = output;
        var patches = new List<(int Index, int Offset, int Size)>();
        foreach (var e in entries)
        {
            var blob = replace.TryGetValue(e.Path, out var r) ? r : data.AsSpan(e.Offset, e.Size).ToArray();
            while (buffer.Length % 0x20 != 0) buffer.WriteByte(0);
            patches.Add((e.Index, (int)buffer.Length, blob.Length));
            buffer.Write(blob);
        }
        while (buffer.Length % 0x20 != 0) buffer.WriteByte(0);
        var result = buffer.ToArray();
        foreach (var (index, offset, size) in patches)
        {
            BinaryPrimitives.WriteUInt32BigEndian(result.AsSpan(root + index * 12 + 4), (uint)offset);
            BinaryPrimitives.WriteUInt32BigEndian(result.AsSpan(root + index * 12 + 8), (uint)size);
        }
        return result;
    }
}
