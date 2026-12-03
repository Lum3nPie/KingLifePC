using System.Buffers.Binary;
using System.Security.Cryptography;

namespace KingLife.Launcher.Core;

/// <summary>
/// Decryption of WAD contents. The title key in the ticket is encrypted with the Wii common key
/// (the key every Wii and Dolphin use for this); the contents are AES-128-CBC with the title key.
/// </summary>
internal static class WiiCrypto
{
    private static readonly byte[] CommonKey = Convert.FromHexString("EBE42A225E8593E448D9C5457381AAF7");

    public static byte[] TitleKeyFromTicket(byte[] ticket)
    {
        if (ticket.Length < 0x1E4) throw new InvalidDataException("Ticket too short");
        var iv = new byte[16];
        ticket.AsSpan(0x1DC, 8).CopyTo(iv);
        using var aes = Aes.Create();
        aes.Key = CommonKey;
        return aes.DecryptCbc(ticket.AsSpan(0x1BF, 16), iv, PaddingMode.None);
    }

    public static ulong TicketTitleId(byte[] ticket) => BinaryPrimitives.ReadUInt64BigEndian(ticket.AsSpan(0x1DC));

    public static byte[] DecryptContent(byte[] titleKey, ushort index, ReadOnlySpan<byte> encrypted, ulong size)
    {
        var iv = new byte[16];
        BinaryPrimitives.WriteUInt16BigEndian(iv, index);
        int aligned = (int)((size + 15) & ~15UL);
        if (encrypted.Length < aligned) throw new InvalidDataException("Content data is truncated");
        using var aes = Aes.Create();
        aes.Key = titleKey;
        var plain = aes.DecryptCbc(encrypted[..aligned], iv, PaddingMode.None);
        return plain.AsSpan(0, (int)size).ToArray();
    }

    public static string Sha1Hex(ReadOnlySpan<byte> data) => Convert.ToHexString(SHA1.HashData(data)).ToLowerInvariant();
}
