namespace KingLife.Launcher.Core;

/// <summary>
/// The one game version KingLife supports: My Life as a King, WiiWare PAL (WFCP), title version 1,
/// and its add-on content (title 00010005-77464350, version 2). The SHA-1 values are the ones the
/// title's own TMD carries for its decrypted contents; they identify the version and are not game data.
/// </summary>
internal static class Pins
{
    public const ulong GameTitleId = 0x0001000157464350UL;
    public const ushort GameTitleVersion = 1;
    public const ushort PalRegion = 2;
    public const ulong DlcTitleId = 0x0001000577464350UL;
    public const ushort DlcTitleVersion = 2;
    public const int DolContentIndex = 1;

    public static readonly string[] GameContentSha1 =
    {
        "5358f7ad1437208695be76e5c78522b553f0ce7d", // 0 banner
        "ab2944ddbae018d562839a4a48b222ada1d3c915", // 1 main.dol
        "eba479b546adf6f581185713fe523519308afae5", // 2 game data (U8)
        "4fad97fd4a288c47e0587f3bbd292379f8709eb9", // 3
        "3644384b0cfc920ef620120e8721bf53c85bda27", // 4
        "096b7bc8616329f32ec0376e438ef5438b0c247a", // 5
        "7fdc480274dc78a026a53036072c2c58e1cd259d", // 6
        "061a4f1d60aec55f0eff6937d52320199f9bb788", // 7
        "74b4f0477e72d798dbece480710139f22f6ae339", // 8
        "58858c8566a55edeecc6ef9182d76b61c3897142", // 9
    };

    public static readonly string[] DlcContentSha1 =
    {
        "2282400a3701571b656d6df1a6af5be05b3a7bd3",
        "a8a3cc1271fb071323134a6173228f5650415e60",
        "536c864f0ba029da4be43e03ba331a138d25925e",
        "fe7aa8f43fcf525d85dc32f48e72e756aa4af1d6",
        "5630735b01a7adc8935bd598c571d313852371fa",
        "f6558e29df651fc39b88f3f10cb4afe212155eee",
        "36a6c465a4b8d36a33f4b01766da6be19e33610c",
        "cbcae97fe14b15f8e29b7b479ae84d33e9f13467",
        "8bab1eabf68e8a4f7a04843718a61e1dc7ea366e",
        "ddf25db1b7185ca837687e013feb28670d28a431",
        "6d7e0f84bc06520eba7515e31b6fae5146247360",
        "84bd205f32d3a0d085e68cade0c93e0617f5e3c4",
        "cc6a9254381b3ec0593741b653dada6ac7122b1c",
        "946eb2efffa7a4c6a99ac6c88958ef1efe90608b",
        "97383248a77cb4ad7cf26c60eb0f891e14ac9c1e",
        "126bbe93dc834a1089cfb9381966c07a830238b1",
    };
}
