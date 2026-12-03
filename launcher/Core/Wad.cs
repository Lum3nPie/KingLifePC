using System.Buffers.Binary;

namespace KingLife.Launcher.Core;

/// <summary>An installable WAD: header, certificate chain, ticket, TMD, encrypted contents, footer.</summary>
internal sealed class Wad
{
    public byte[] Ticket { get; }
    public Tmd Tmd { get; }
    private readonly byte[] _file;
    private readonly long _dataOffset;
    private readonly long _dataSize;

    private static long Align(long value) => (value + 0x3F) & ~0x3FL;

    public Wad(byte[] file)
    {
        _file = file;
        if (file.Length < 0x40) throw new InvalidDataException("Not a WAD file");
        uint headerSize = BinaryPrimitives.ReadUInt32BigEndian(file);
        ushort type = BinaryPrimitives.ReadUInt16BigEndian(file.AsSpan(4));
        if (headerSize != 0x20 || (type != 0x4973 && type != 0x6962 && type != 0x426B))
            throw new InvalidDataException("Not a WAD file");
        uint certSize = BinaryPrimitives.ReadUInt32BigEndian(file.AsSpan(8));
        uint ticketSize = BinaryPrimitives.ReadUInt32BigEndian(file.AsSpan(0x10));
        uint tmdSize = BinaryPrimitives.ReadUInt32BigEndian(file.AsSpan(0x14));
        uint dataSize = BinaryPrimitives.ReadUInt32BigEndian(file.AsSpan(0x18));
        long certAt = Align(headerSize);
        long ticketAt = certAt + Align(certSize);
        long tmdAt = ticketAt + Align(ticketSize);
        _dataOffset = tmdAt + Align(tmdSize);
        _dataSize = dataSize;
        if (_dataOffset > file.Length) throw new InvalidDataException("The WAD file is truncated");
        Ticket = file.AsSpan((int)ticketAt, (int)ticketSize).ToArray();
        Tmd = new Tmd(file.AsSpan((int)tmdAt, (int)tmdSize).ToArray());
    }

    /// <summary>Decrypted contents by index, in TMD order; a content past the end of the data is left out.</summary>
    public IEnumerable<(TmdContent Content, byte[] Data)> DecryptedContents()
    {
        var key = WiiCrypto.TitleKeyFromTicket(Ticket);
        long at = _dataOffset;
        long end = Math.Min(_file.LongLength, _dataOffset + _dataSize);
        foreach (var content in Tmd.Contents)
        {
            long aligned = (long)((content.Size + 15) & ~15UL);
            if (at + aligned > end) yield break;
            yield return (content, WiiCrypto.DecryptContent(key, content.Index, _file.AsSpan((int)at, (int)aligned), content.Size));
            at = Align(at + aligned);
        }
    }
}
