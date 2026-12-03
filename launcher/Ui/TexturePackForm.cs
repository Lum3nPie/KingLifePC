using System.Diagnostics;
using System.Text.RegularExpressions;
using KingLife.Launcher.Core;
using Microsoft.Win32;
using static KingLife.Launcher.Ui.Strings;

namespace KingLife.Launcher.Ui;

/// <summary>
/// Texture packs, like the launcher of The Last Guardian port: choose the active pack, and build a
/// pack from the player's own game files with an AI upscaler (texpack\texpack.ps1: generator kit of
/// The Last Guardian port + 4x-UltraSharp, then port\tools\texpack\lk_texpack.py).
/// </summary>
internal sealed class TexturePackForm : Form
{
    private readonly InstallLayout _layout;
    private readonly ConfigFile _config;
    private readonly ComboBox _pack = new() { DropDownStyle = ComboBoxStyle.DropDownList, Width = 320 };
    private readonly ComboBox _gpu = new() { DropDownStyle = ComboBoxStyle.DropDownList, Width = 520 };
    private readonly TextBox _name = new() { Width = 320, Text = "UltraSharp 4x" };
    private readonly ComboBox _scale = new() { DropDownStyle = ComboBoxStyle.DropDownList, Width = 120 };
    private readonly ComboBox _maxSize = new() { DropDownStyle = ComboBoxStyle.DropDownList, Width = 120 };
    private readonly CheckBox _all = new() { AutoSize = true };
    private readonly Button _start = new() { AutoSize = true }, _stop = new() { AutoSize = true, Enabled = false };
    private readonly Button _log = new() { AutoSize = true, Enabled = false };
    private readonly ProgressBar _bar = new() { Width = 640, Height = 20, Maximum = 1000 };
    private readonly Label _status = new() { AutoSize = true, MaximumSize = new Size(640, 0) };
    private readonly TextBox _output = new()
    {
        Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical, Width = 640, Height = 150,
        Font = new Font("Consolas", 8.5f), WordWrap = false,
    };
    private Process? _process;
    private string _buildingName = "";

    private static readonly int[] Scales = { 2, 4, 6, 8 };
    private static readonly int[] MaxSizes = { 2048, 4096, 8192 };
    private static readonly string[] Gpus = { "nvidia", "amd", "cpu" };

    public TexturePackForm(InstallLayout layout)
    {
        _layout = layout;
        _config = new ConfigFile(layout.ConfigFile);
        Text = T("tp_title");
        Font = new Font("Segoe UI", 10f);
        AutoScaleMode = AutoScaleMode.Dpi;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = MinimizeBox = false;
        StartPosition = FormStartPosition.CenterParent;
        AutoSize = true;
        AutoSizeMode = AutoSizeMode.GrowAndShrink;
        Padding = new Padding(16);

        var col = new TableLayoutPanel { AutoSize = true, ColumnCount = 1, Dock = DockStyle.Top };
        Label Para(string text, bool bold = false) => new()
        {
            Text = text, AutoSize = true, MaximumSize = new Size(640, 0), Margin = new Padding(0, 8, 0, 4),
            Font = bold ? new Font("Segoe UI Semibold", 10f) : null,
        };
        FlowLayoutPanel Row(params Control[] controls)
        {
            var row = new FlowLayoutPanel { AutoSize = true, WrapContents = false, Margin = new Padding(0, 2, 0, 2) };
            foreach (var c in controls) { c.Margin = new Padding(0, 0, 8, 0); row.Controls.Add(c); }
            return row;
        }
        Label Cell(string text) => new() { Text = text, AutoSize = true, Anchor = AnchorStyles.Left, Padding = new Padding(0, 5, 0, 0) };

        // Active pack (also in the game: F10 > Video > Textures).
        col.Controls.Add(Para(T("tp_active"), true));
        _pack.SelectedIndexChanged += (_, _) => SavePack();
        var openPacks = new Button { Text = T("tp_open_folder"), AutoSize = true };
        openPacks.Click += (_, _) => OpenInExplorer(PacksDirectory);
        col.Controls.Add(Row(_pack, openPacks));
        col.Controls.Add(Para(T("tp_active_note")));

        // Builder.
        col.Controls.Add(Para(T("tp_build"), true));
        col.Controls.Add(Para(T("tp_build_intro")));
        _gpu.Items.AddRange(new object[] { T("tp_gpu_nvidia"), T("tp_gpu_amd"), T("tp_gpu_cpu") });
        _gpu.SelectedIndex = DetectGpu();
        _scale.Items.AddRange(Scales.Select(v => (object)$"{v}x").ToArray());
        _scale.SelectedIndex = 1;
        _maxSize.Items.AddRange(MaxSizes.Select(v => (object)v.ToString()).ToArray());
        _maxSize.SelectedIndex = 1;
        _all.Text = T("tp_all");
        var grid = new TableLayoutPanel { AutoSize = true, ColumnCount = 2, Margin = new Padding(0, 4, 0, 4) };
        void GridRow(string label, Control control)
        {
            grid.Controls.Add(Cell(label));
            control.Margin = new Padding(8, 2, 0, 2);
            grid.Controls.Add(control);
        }
        GridRow(T("tp_gpu"), _gpu);
        GridRow(T("tp_name"), _name);
        GridRow(T("tp_scale"), _scale);
        GridRow(T("tp_max_size"), _maxSize);
        GridRow("", _all);
        col.Controls.Add(grid);
        col.Controls.Add(Para(T("tp_warning")));

        _start.Text = T("tp_start");
        _stop.Text = T("tp_stop");
        _log.Text = T("tp_open_log");
        _start.Click += (_, _) => StartBuild();
        _stop.Click += (_, _) => StopBuild();
        _log.Click += (_, _) => { if (File.Exists(LogPath(PackName))) OpenInExplorer(LogPath(PackName)); };
        _name.TextChanged += (_, _) => _log.Enabled = File.Exists(LogPath(PackName));
        _log.Enabled = File.Exists(LogPath(PackName));
        col.Controls.Add(Row(_start, _stop, _log));
        _bar.Margin = new Padding(0, 8, 0, 4);
        col.Controls.Add(_bar);
        col.Controls.Add(_status);
        _output.Margin = new Padding(0, 4, 0, 4);
        col.Controls.Add(_output);

        var close = new Button { Text = T("close"), AutoSize = true, DialogResult = DialogResult.Cancel, Margin = new Padding(0, 8, 0, 0) };
        col.Controls.Add(close);
        CancelButton = close;
        Controls.Add(col);
        RefreshPacks();
    }

    // ---------------------------------------------------------------- paths

    private string PacksDirectory => Path.Combine(_layout.UserData, "texture_packs");
    private string LogPath(string name) => Path.Combine(PacksDirectory, name + ".build.log");
    private string PackName => string.Concat(_name.Text.Trim().Where(c => !Path.GetInvalidFileNameChars().Contains(c)));

    /// <summary>texpack\texpack.ps1 of the installation, else the one next to this launcher (package).</summary>
    private string? BuilderScript()
    {
        foreach (var dir in new[] { _layout.Root, AppContext.BaseDirectory })
        {
            var script = Path.Combine(dir, "texpack", "texpack.ps1");
            if (File.Exists(script)) return script;
        }
        return null;
    }

    private static void OpenInExplorer(string path)
    {
        if (!File.Exists(path)) Directory.CreateDirectory(path);
        Process.Start(new ProcessStartInfo { FileName = path, UseShellExecute = true });
    }

    // ---------------------------------------------------------------- active pack

    private void RefreshPacks()
    {
        var active = _config.GetString("video", "texture_pack") ?? "";
        var packs = Directory.Exists(PacksDirectory)
            ? Directory.GetDirectories(PacksDirectory).Select(Path.GetFileName).OfType<string>()
                .Where(n => !n.EndsWith(".work", StringComparison.OrdinalIgnoreCase)).OrderBy(n => n).ToList()
            : new List<string>();
        _pack.BeginUpdate();
        _pack.Items.Clear();
        _pack.Items.Add(T("tp_off"));
        foreach (var p in packs) _pack.Items.Add(p);
        _pack.SelectedIndex = Math.Max(0, packs.IndexOf(active) + 1);
        _pack.EndUpdate();
    }

    private void SavePack()
    {
        var name = _pack.SelectedIndex <= 0 ? "" : (string)_pack.SelectedItem!;
        if ((_config.GetString("video", "texture_pack") ?? "") == name) return;
        _config.SetString("video", "texture_pack", name);
        _config.Save();
    }

    // ---------------------------------------------------------------- builder

    /// <summary>NVIDIA if the PC has an NVIDIA card, else AMD/Intel (DirectML) if it has one, else CPU.</summary>
    private static int DetectGpu()
    {
        try
        {
            using var classKey = Registry.LocalMachine.OpenSubKey(
                @"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}");
            var names = classKey?.GetSubKeyNames()
                .Select(n => { try { return classKey.OpenSubKey(n)?.GetValue("DriverDesc") as string; } catch { return null; } })
                .OfType<string>().ToList() ?? new List<string>();
            if (names.Any(n => n.Contains("NVIDIA", StringComparison.OrdinalIgnoreCase))) return 0;
            if (names.Any(n => n.Contains("AMD", StringComparison.OrdinalIgnoreCase) || n.Contains("Radeon", StringComparison.OrdinalIgnoreCase)
                               || n.Contains("Intel", StringComparison.OrdinalIgnoreCase))) return 1;
        }
        catch { }
        return 2;
    }

    private void SetRunning(bool running)
    {
        _start.Enabled = !running;
        _stop.Enabled = running;
        _gpu.Enabled = _name.Enabled = _scale.Enabled = _maxSize.Enabled = _all.Enabled = !running;
    }

    private void StartBuild()
    {
        var name = PackName;
        if (name.Length == 0) { MessageBox.Show(this, T("tp_need_name"), Text); return; }
        var script = BuilderScript();
        if (script is null) { MessageBox.Show(this, T("tp_no_script"), Text, MessageBoxButtons.OK, MessageBoxIcon.Error); return; }
        if (GameLauncher.IsRunning() &&
            MessageBox.Show(this, T("tp_game_running"), Text, MessageBoxButtons.YesNo, MessageBoxIcon.Warning) != DialogResult.Yes) return;
        if (MessageBox.Show(this, T("tp_confirm", _gpu.SelectedItem!), Text, MessageBoxButtons.OKCancel, MessageBoxIcon.Information) != DialogResult.OK) return;

        Directory.CreateDirectory(PacksDirectory);
        var psi = new ProcessStartInfo
        {
            FileName = Path.Combine(Environment.SystemDirectory, @"WindowsPowerShell\v1.0\powershell.exe"),
            UseShellExecute = false, CreateNoWindow = true,
            RedirectStandardOutput = true, RedirectStandardError = true,
            WorkingDirectory = Path.GetDirectoryName(script)!,
        };
        foreach (var a in new[] { "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", script,
                     "-Gpu", Gpus[_gpu.SelectedIndex], "-Name", name, "-Game", _layout.DataRoot, "-Packs", PacksDirectory,
                     "-Scale", Scales[_scale.SelectedIndex].ToString(), "-MaxSize", MaxSizes[_maxSize.SelectedIndex].ToString() })
            psi.ArgumentList.Add(a);
        if (_all.Checked) psi.ArgumentList.Add("-All");

        _output.Clear();
        _bar.Value = 0;
        _status.Text = T("tp_running");
        _buildingName = name;
        try
        {
            _process = new Process { StartInfo = psi, EnableRaisingEvents = true };
            _process.OutputDataReceived += (_, e) => { if (e.Data is not null) BeginInvoke(() => OnLine(e.Data)); };
            _process.ErrorDataReceived += (_, e) => { if (e.Data is not null) BeginInvoke(() => OnLine(e.Data)); };
            _process.Exited += (_, _) => BeginInvoke(OnExited);
            _process.Start();
            try { _process.PriorityClass = ProcessPriorityClass.BelowNormal; } catch { }
            _process.BeginOutputReadLine();
            _process.BeginErrorReadLine();
            SetRunning(true);
            _log.Enabled = true;
        }
        catch (Exception e)
        {
            _process = null;
            _status.Text = e.Message;
        }
    }

    private static readonly Regex Done = new(@"(\d+)/(\d+) done", RegexOptions.Compiled);
    private static readonly Regex Encoded = new(@"(\d+)/(\d+) encoded", RegexOptions.Compiled);

    private void OnLine(string line)
    {
        _output.AppendText(line + Environment.NewLine);
        // Upscale = 0..90 %, encode = 90..100 %.
        if (Done.Match(line) is { Success: true } d && int.TryParse(d.Groups[2].Value, out var n) && n > 0)
        {
            _bar.Value = Math.Clamp(int.Parse(d.Groups[1].Value) * 900 / n, 0, 1000);
            var left = line.IndexOf("about", StringComparison.Ordinal);
            _status.Text = T("tp_running") + (left > 0 ? " " + line[left..].Trim() : "");
        }
        else if (Encoded.Match(line) is { Success: true } e && int.TryParse(e.Groups[2].Value, out var m) && m > 0)
        {
            _bar.Value = Math.Clamp(900 + int.Parse(e.Groups[1].Value) * 100 / m, 0, 1000);
            _status.Text = T("tp_encoding");
        }
        else if (line.Contains("] download ", StringComparison.Ordinal) || line.Contains("unpacking", StringComparison.Ordinal))
        {
            _status.Text = line[(line.IndexOf(']') + 1)..].Trim();
        }
    }

    private void OnExited()
    {
        if (_process is null) return;
        int code = -1;
        try { code = _process.ExitCode; } catch { }
        _process.Dispose();
        _process = null;
        SetRunning(false);
        if (code == 0)
        {
            _bar.Value = 1000;
            _status.Text = T("tp_done", _buildingName);
            // Like the Last Guardian launcher: the new pack becomes the active one.
            _config.SetString("video", "texture_pack", _buildingName);
            _config.Save();
            RefreshPacks();
        }
        else
        {
            _status.Text = T("tp_stopped");
        }
    }

    private void StopBuild()
    {
        if (_process is null) return;
        try { _process.Kill(entireProcessTree: true); } catch { }
    }

    protected override void OnFormClosing(FormClosingEventArgs e)
    {
        if (_process is not null)
        {
            if (MessageBox.Show(this, T("tp_confirm_stop"), Text, MessageBoxButtons.YesNo) != DialogResult.Yes) { e.Cancel = true; return; }
            StopBuild();
        }
        base.OnFormClosing(e);
    }
}
