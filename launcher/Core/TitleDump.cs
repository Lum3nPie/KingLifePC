namespace KingLife.Launcher.Core;

internal enum DumpKind { Game, Dlc }

/// <summary>
/// The decrypted contents of the game or of its add-on content, read from a .wad file or from a
/// folder of extracted contents (<c>&lt;index or id&gt;.app</c> + the title's .tmd, and a .tik when the
/// contents are still encrypted). Every content is checked against the SHA-1 of the supported version.
/// </summary>
internal sealed class TitleDump
{
    public DumpKind Kind { get; }
    public Tmd Tmd { get; }
    public byte[]? Ticket { get; }
    public SortedDictionary<int, byte[]> Contents { get; } = new();

    private TitleDump(DumpKind kind, Tmd tmd, byte[]? ticket)
    {
        Kind = kind;
        Tmd = tmd;
        Ticket = ticket;
    }

    public static TitleDump Load(string path, DumpKind kind)
    {
        if (File.Exists(path)) return FromWad(path, kind);
        if (Directory.Exists(path)) return FromFolder(path, kind);
        throw new UserFacingException("err_not_found", path);
    }

    private static void CheckTitle(Tmd tmd, DumpKind kind)
    {
        ulong expected = kind == DumpKind.Game ? Pins.GameTitleId : Pins.DlcTitleId;
        if (tmd.TitleId != expected)
        {
            if (kind == DumpKind.Game && tmd.TitleId == Pins.DlcTitleId) throw new UserFacingException("err_is_dlc");
            if (kind == DumpKind.Dlc && tmd.TitleId == Pins.GameTitleId) throw new UserFacingException("err_is_game");
            if ((tmd.TitleId & 0xFFFFFF00UL) == (expected & 0xFFFFFF00UL))
                throw new UserFacingException("err_wrong_region", TitleIdText(tmd.TitleId));
            throw new UserFacingException("err_wrong_title", TitleIdText(tmd.TitleId));
        }
        ushort version = kind == DumpKind.Game ? Pins.GameTitleVersion : Pins.DlcTitleVersion;
        if (tmd.TitleVersion != version) throw new UserFacingException("err_wrong_version", tmd.TitleVersion, version);
        if (kind == DumpKind.Game && tmd.Region != Pins.PalRegion) throw new UserFacingException("err_wrong_region", TitleIdText(tmd.TitleId));
    }

    public static string TitleIdText(ulong titleId)
    {
        var low = (uint)titleId;
        var chars = new char[4];
        for (int i = 0; i < 4; i++)
        {
            char c = (char)((low >> (24 - 8 * i)) & 0xFF);
            chars[i] = c >= 0x20 && c < 0x7F ? c : '?';
        }
        return $"{titleId >> 32:X8}-{low:X8} ({new string(chars)})";
    }

    private static string PinnedSha1(DumpKind kind, int index)
    {
        var pins = kind == DumpKind.Game ? Pins.GameContentSha1 : Pins.DlcContentSha1;
        return index < pins.Length ? pins[index] : "";
    }

    private void Accept(TmdContent content, byte[] data)
    {
        var sha1 = WiiCrypto.Sha1Hex(data);
        if (sha1 != Convert.ToHexString(content.Sha1).ToLowerInvariant() || sha1 != PinnedSha1(Kind, content.Index))
            throw new UserFacingException("err_bad_content", content.Index);
        Contents[content.Index] = data;
    }

    private void CheckComplete()
    {
        if (Kind == DumpKind.Game)
        {
            foreach (var content in Tmd.Contents)
                if (!Contents.ContainsKey(content.Index)) throw new UserFacingException("err_missing_content", content.Index);
        }
        else if (Contents.Count == 0)
        {
            throw new UserFacingException("err_no_dlc_content");
        }
    }

    private static TitleDump FromWad(string path, DumpKind kind)
    {
        Wad wad;
        try { wad = new Wad(File.ReadAllBytes(path)); }
        catch (InvalidDataException) { throw new UserFacingException("err_not_wad", Path.GetFileName(path)); }
        CheckTitle(wad.Tmd, kind);
        var dump = new TitleDump(kind, wad.Tmd, wad.Ticket);
        foreach (var (content, data) in wad.DecryptedContents())
        {
            dump.Accept(content, data);
        }
        dump.CheckComplete();
        return dump;
    }

    private static TitleDump FromFolder(string folder, DumpKind kind)
    {
        ulong titleId = kind == DumpKind.Game ? Pins.GameTitleId : Pins.DlcTitleId;
        string idName = titleId.ToString("x16");
        var tmdPath = new[] { idName + ".tmd", "title.tmd", "tmd", "tmd.bin" }
            .Select(n => Path.Combine(folder, n)).FirstOrDefault(File.Exists)
            ?? Directory.EnumerateFiles(folder, "*.tmd").FirstOrDefault();
        if (tmdPath is null)
        {
            // A folder that holds a single .wad is fine too.
            var wads = Directory.GetFiles(folder, "*.wad");
            if (wads.Length == 1) return FromWad(wads[0], kind);
            throw new UserFacingException("err_no_tmd", folder);
        }
        Tmd tmd;
        try { tmd = new Tmd(File.ReadAllBytes(tmdPath)); }
        catch (InvalidDataException) { throw new UserFacingException("err_no_tmd", folder); }
        CheckTitle(tmd, kind);

        var ticketPath = new[] { idName + ".tik", "title.tik", "cetk", "ticket.bin" }
            .Select(n => Path.Combine(folder, n)).FirstOrDefault(File.Exists)
            ?? Directory.EnumerateFiles(folder, "*.tik").FirstOrDefault();
        byte[]? ticket = ticketPath is null ? null : File.ReadAllBytes(ticketPath);
        byte[]? titleKey = null;

        var dump = new TitleDump(kind, tmd, ticket);
        foreach (var content in tmd.Contents)
        {
            var file = new[] { $"{content.Index:x8}.app", $"{content.Id:x8}.app", $"{content.Index:X8}.app", $"{content.Id:X8}.app",
                               $"{content.Id:x8}", $"{content.Index:x8}" }
                .Select(n => Path.Combine(folder, n)).FirstOrDefault(File.Exists);
            // Extraction tools often save the program content as main.dol instead of 00000001.app.
            if (file is null && kind == DumpKind.Game && content.Index == Pins.DolContentIndex &&
                File.Exists(Path.Combine(folder, "main.dol")))
                file = Path.Combine(folder, "main.dol");
            if (file is null) continue; // CheckComplete decides whether this is an error
            var data = File.ReadAllBytes(file);
            if ((ulong)data.Length >= content.Size)
            {
                var plain = data.AsSpan(0, (int)content.Size).ToArray();
                if (WiiCrypto.Sha1Hex(plain) == Convert.ToHexString(content.Sha1).ToLowerInvariant())
                {
                    dump.Accept(content, plain);
                    continue;
                }
            }
            // Still encrypted (as in a NUS download or a raw NAND title): decrypt with the ticket.
            if (ticket is null) throw new UserFacingException("err_bad_content", content.Index);
            titleKey ??= WiiCrypto.TitleKeyFromTicket(ticket);
            byte[] decrypted;
            try { decrypted = WiiCrypto.DecryptContent(titleKey, content.Index, data, content.Size); }
            catch (InvalidDataException) { throw new UserFacingException("err_bad_content", content.Index); }
            dump.Accept(content, decrypted);
        }
        dump.CheckComplete();
        return dump;
    }
}
