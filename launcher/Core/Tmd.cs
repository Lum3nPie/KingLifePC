using System.Buffers.Binary;

namespace KingLife.Launcher.Core;

internal sealed record TmdContent(uint Id, ushort Index, ushort Type, ulong Size, byte[] Sha1);

/// <summary>A title metadata (TMD) file, RSA-2048 signed (the only signature Wii titles use).</summary>
internal sealed class Tmd
{
    public byte[] Raw { get; }
    public ulong TitleId { get; }
    public ushort Region { get; }
    public ushort TitleVersion { get; }
    public IReadOnlyList<TmdContent> Contents { get; }

    public Tmd(byte[] raw)
    {
        if (raw.Length < 0x1E4) throw new InvalidDataException("TMD too short");
        if (BinaryPrimitives.ReadUInt32BigEndian(raw) != 0x00010001)
            throw new InvalidDataException("Unknown TMD signature type");
        TitleId = BinaryPrimitives.ReadUInt64BigEndian(raw.AsSpan(0x18C));
        Region = BinaryPrimitives.ReadUInt16BigEndian(raw.AsSpan(0x19C));
        TitleVersion = BinaryPrimitives.ReadUInt16BigEndian(raw.AsSpan(0x1DC));
        int count = BinaryPrimitives.ReadUInt16BigEndian(raw.AsSpan(0x1DE));
        int length = 0x1E4 + 36 * count;
        if (raw.Length < length) throw new InvalidDataException("TMD too short for its contents");
        var list = new List<TmdContent>(count);
        for (int i = 0; i < count; i++)
        {
            var at = raw.AsSpan(0x1E4 + 36 * i);
            list.Add(new TmdContent(
                BinaryPrimitives.ReadUInt32BigEndian(at),
                BinaryPrimitives.ReadUInt16BigEndian(at[4..]),
                BinaryPrimitives.ReadUInt16BigEndian(at[6..]),
                BinaryPrimitives.ReadUInt64BigEndian(at[8..]),
                at.Slice(16, 20).ToArray()));
        }
        Contents = list;
        Raw = raw.AsSpan(0, length).ToArray();
    }
}
