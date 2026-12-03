namespace KingLife.Launcher.Core;

/// <summary>Nintendo LZ11 (".press" files). Port of port/tools/lz11.py.</summary>
internal static class Lz11
{
    public static byte[] Decompress(byte[] src)
    {
        if (src.Length < 4 || src[0] != 0x11) throw new InvalidDataException("not LZ11 data");
        int size = src[1] | src[2] << 8 | src[3] << 16;
        int pos = 4;
        if (size == 0)
        {
            size = BitConverter.ToInt32(src, 4);
            pos = 8;
        }
        var output = new byte[size];
        int n = 0;
        while (n < size)
        {
            int flags = src[pos++];
            for (int bit = 7; bit >= 0 && n < size; bit--)
            {
                if (((flags >> bit) & 1) == 0)
                {
                    output[n++] = src[pos++];
                    continue;
                }
                int b0 = src[pos];
                int ind = b0 >> 4;
                int length, disp;
                if (ind == 0)
                {
                    length = (((b0 & 0xF) << 4) | (src[pos + 1] >> 4)) + 0x11;
                    disp = ((src[pos + 1] & 0xF) << 8) | src[pos + 2];
                    pos += 3;
                }
                else if (ind == 1)
                {
                    length = (((b0 & 0xF) << 12) | (src[pos + 1] << 4) | (src[pos + 2] >> 4)) + 0x111;
                    disp = ((src[pos + 2] & 0xF) << 8) | src[pos + 3];
                    pos += 4;
                }
                else
                {
                    length = ind + 1;
                    disp = ((b0 & 0xF) << 8) | src[pos + 1];
                    pos += 2;
                }
                int start = n - disp - 1;
                if (start < 0) throw new InvalidDataException("bad LZ11 back-reference");
                for (int i = 0; i < length && n < size; i++) output[n++] = output[start + i];
            }
        }
        return output;
    }

    private const int Window = 0x1000;
    private const int MaxLen = 0x10110;
    private const int Chain = 32;

    public static byte[] Compress(byte[] data)
    {
        int n = data.Length;
        var output = new List<byte>(n / 2 + 16) { 0x11 };
        if (n < 0x1000000)
        {
            output.Add((byte)n); output.Add((byte)(n >> 8)); output.Add((byte)(n >> 16));
        }
        else
        {
            output.AddRange(new byte[3]);
            output.AddRange(BitConverter.GetBytes(n));
        }
        var heads = new Dictionary<int, List<int>>();
        int Key(int p) => data[p] << 16 | data[p + 1] << 8 | data[p + 2];
        void Insert(int p)
        {
            if (p + 3 > n) return;
            int key = Key(p);
            if (!heads.TryGetValue(key, out var chain)) heads[key] = chain = new List<int>();
            chain.Add(p);
            if (chain.Count > Chain * 4) chain.RemoveRange(0, chain.Count - Chain);
        }
        int pos = 0;
        while (pos < n)
        {
            int flagAt = output.Count;
            output.Add(0);
            int flags = 0;
            for (int bit = 7; bit >= 0; bit--)
            {
                if (pos >= n) break;
                int bestLen = 0, bestDisp = 0;
                if (pos + 3 <= n && heads.TryGetValue(Key(pos), out var chain))
                {
                    int limit = Math.Min(MaxLen, n - pos);
                    int first = Math.Max(0, chain.Count - Chain);
                    for (int c = chain.Count - 1; c >= first; c--)
                    {
                        int cand = chain[c];
                        int disp = pos - cand;
                        if (disp > Window) break;
                        int length = 3;
                        while (length < limit && data[cand + length] == data[pos + length]) length++;
                        if (length > bestLen)
                        {
                            bestLen = length;
                            bestDisp = disp;
                            if (length == limit) break;
                        }
                    }
                }
                if (bestLen >= 3)
                {
                    flags |= 1 << bit;
                    int d = bestDisp - 1;
                    if (bestLen <= 0x10)
                    {
                        output.Add((byte)(((bestLen - 1) << 4) | (d >> 8))); output.Add((byte)d);
                    }
                    else if (bestLen <= 0x110)
                    {
                        int l = bestLen - 0x11;
                        output.Add((byte)(l >> 4)); output.Add((byte)(((l & 0xF) << 4) | (d >> 8))); output.Add((byte)d);
                    }
                    else
                    {
                        int l = bestLen - 0x111;
                        output.Add((byte)(0x10 | (l >> 12))); output.Add((byte)(l >> 4));
                        output.Add((byte)(((l & 0xF) << 4) | (d >> 8))); output.Add((byte)d);
                    }
                    for (int p = pos; p < pos + bestLen; p++) Insert(p);
                    pos += bestLen;
                }
                else
                {
                    output.Add(data[pos]);
                    Insert(pos);
                    pos++;
                }
            }
            output[flagAt] = (byte)flags;
        }
        while (output.Count % 4 != 0) output.Add(0);
        return output.ToArray();
    }
}
