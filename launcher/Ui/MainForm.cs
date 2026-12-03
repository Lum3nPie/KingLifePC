using System.Diagnostics;
using KingLife.Launcher.Core;
using static KingLife.Launcher.Ui.Strings;

namespace KingLife.Launcher.Ui;

internal sealed class MainForm : Form
{
    private readonly LauncherState _state;
    private InstallLayout? _installation;
    private bool _forceSetup;

    // Setup page state, kept when the language changes.
    private string _gamePath = "", _dlcPath = "", _installDir = "";
    private TitleDump? _game, _dlc;
    private string _gameStatus = "", _dlcStatus = "";
    private bool _gameStatusOk, _dlcStatusOk;
    private bool _shortcut = true;
    private CancellationTokenSource? _installCancel;

    private readonly Panel _body = new() { Dock = DockStyle.Fill, Padding = new Padding(16), AutoScroll = true };

    public MainForm()
    {
        _state = LauncherState.Load();
        if (_state.Language is "en" or "fr") Strings.Language = _state.Language;
        _installation = _state.FindInstallation();
        _installDir = _state.InstallDir ?? Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", "KingLife");

        Font = new Font("Segoe UI", 10f);
        AutoScaleMode = AutoScaleMode.Dpi;
        StartPosition = FormStartPosition.CenterScreen;
        ClientSize = new Size(760, 560);
        MinimumSize = new Size(640, 480);
        try { Icon = Icon.ExtractAssociatedIcon(Environment.ProcessPath!); } catch { }
        Controls.Add(_body);
        Controls.Add(BuildHeader());
        Rebuild();
    }

    private Label _title = null!;
    private ComboBox _language = null!;

    private Control BuildHeader()
    {
        var header = new Panel { Dock = DockStyle.Top, Height = 56, Padding = new Padding(16, 8, 16, 8), BackColor = Color.FromArgb(40, 34, 64) };
        _title = new Label { AutoSize = true, ForeColor = Color.White, Font = new Font("Segoe UI Semibold", 16f), Location = new Point(16, 10) };
        _language = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 120, Anchor = AnchorStyles.Top | AnchorStyles.Right };
        _language.Items.AddRange(new object[] { "English", "Français" });
        _language.SelectedIndex = Strings.Language == "fr" ? 1 : 0;
        _language.SelectedIndexChanged += (_, _) =>
        {
            Strings.Language = _language.SelectedIndex == 1 ? "fr" : "en";
            _state.Language = Strings.Language;
            _state.Save();
            Rebuild();
        };
        header.Controls.Add(_title);
        header.Controls.Add(_language);
        header.Resize += (_, _) => _language.Location = new Point(header.ClientSize.Width - _language.Width - 16, 14);
        return header;
    }

    private void Rebuild()
    {
        Text = T("app_title");
        _title.Text = T("app_title");
        _body.SuspendLayout();
        _body.Controls.Clear();
        if (_installation is not null && !_forceSetup) BuildInstalledPage(_installation);
        else BuildSetupPage();
        _body.ResumeLayout();
    }

    // ---------------------------------------------------------------- setup page

    private TableLayoutPanel NewColumn() => new()
    {
        Dock = DockStyle.Top, AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink, ColumnCount = 1,
        ColumnStyles = { new ColumnStyle(SizeType.Percent, 100) },
    };

    private static Label Para(string text, bool bold = false) => new()
    {
        Text = text, AutoSize = true, MaximumSize = new Size(700, 0), Margin = new Padding(0, 8, 0, 4),
        Font = bold ? new Font("Segoe UI Semibold", 10f) : null,
    };

    private static Label Status(string text, bool ok) => new()
    {
        Text = text, AutoSize = true, MaximumSize = new Size(700, 0), Margin = new Padding(0, 2, 0, 6),
        ForeColor = ok ? Color.FromArgb(0, 120, 40) : Color.FromArgb(180, 30, 30),
    };

    private FlowLayoutPanel PathRow(TextBox box, params Button[] buttons)
    {
        var row = new FlowLayoutPanel { AutoSize = true, WrapContents = false, Margin = new Padding(0) };
        box.Width = 420;
        row.Controls.Add(box);
        foreach (var b in buttons) row.Controls.Add(b);
        return row;
    }

    private static Button Btn(string text, EventHandler onClick)
    {
        var b = new Button { Text = text, AutoSize = true, Margin = new Padding(6, 0, 0, 0) };
        b.Click += onClick;
        return b;
    }

    private void BuildSetupPage()
    {
        var package = PackageLayout.FromLauncher();
        var col = NewColumn();
        col.Controls.Add(Para(T("setup_intro")));
        if (package is null) col.Controls.Add(Status(T("no_package"), false));

        col.Controls.Add(Para(T("dump_label"), true));
        var gameBox = new TextBox { Text = _gamePath, ReadOnly = true };
        col.Controls.Add(PathRow(gameBox,
            Btn(T("browse_wad"), (_, _) => PickWad(path => SetGame(path))),
            Btn(T("browse_folder"), (_, _) => PickFolder(path => SetGame(path)))));
        if (_gameStatus.Length > 0) col.Controls.Add(Status(_gameStatus, _gameStatusOk));

        col.Controls.Add(Para(T("dlc_label"), true));
        var dlcBox = new TextBox { Text = _dlcPath, ReadOnly = true };
        col.Controls.Add(PathRow(dlcBox,
            Btn(T("browse_wad"), (_, _) => PickWad(path => SetDlc(path))),
            Btn(T("browse_folder"), (_, _) => PickFolder(path => SetDlc(path))),
            Btn(T("clear"), (_, _) => { _dlcPath = ""; _dlc = null; _dlcStatus = ""; Rebuild(); })));
        if (_dlcStatus.Length > 0) col.Controls.Add(Status(_dlcStatus, _dlcStatusOk));

        col.Controls.Add(Para(T("dir_label"), true));
        var dirBox = new TextBox { Text = _installDir };
        dirBox.TextChanged += (_, _) => _installDir = dirBox.Text;
        col.Controls.Add(PathRow(dirBox, Btn(T("browse"), (_, _) => PickFolder(path => { _installDir = path; Rebuild(); }))));

        var shortcut = new CheckBox { Text = T("shortcut"), Checked = _shortcut, AutoSize = true, Margin = new Padding(0, 8, 0, 8) };
        shortcut.CheckedChanged += (_, _) => _shortcut = shortcut.Checked;
        col.Controls.Add(shortcut);

        var buttons = new FlowLayoutPanel { AutoSize = true, Margin = new Padding(0, 8, 0, 0) };
        var install = new Button { Text = T("install"), AutoSize = true, Enabled = package is not null && _game is not null, Padding = new Padding(16, 4, 16, 4) };
        install.Click += async (_, _) => await RunInstall(package!);
        buttons.Controls.Add(install);
        if (_installation is not null)
            buttons.Controls.Add(Btn(T("cancel"), (_, _) => { _forceSetup = false; Rebuild(); }));
        col.Controls.Add(buttons);
        _body.Controls.Add(col);
    }

    private void PickWad(Action<string> then)
    {
        using var dialog = new OpenFileDialog { Filter = "WAD (*.wad)|*.wad|*.*|*.*", CheckFileExists = true };
        if (dialog.ShowDialog(this) == DialogResult.OK) then(dialog.FileName);
    }

    private void PickFolder(Action<string> then)
    {
        using var dialog = new FolderBrowserDialog { UseDescriptionForTitle = true, ShowNewFolderButton = true };
        if (dialog.ShowDialog(this) == DialogResult.OK) then(dialog.SelectedPath);
    }

    private async Task<(TitleDump? Dump, string Status, bool Ok)> Check(string path, DumpKind kind)
    {
        UseWaitCursor = true;
        try
        {
            var dump = await Task.Run(() => TitleDump.Load(path, kind));
            return (dump, kind == DumpKind.Game ? T("dump_ok") : T("dlc_ok", dump.Contents.Count), true);
        }
        catch (UserFacingException e) { return (null, T(e.Key, e.Args), false); }
        catch (Exception e) { return (null, e.Message, false); }
        finally { UseWaitCursor = false; }
    }

    private async void SetGame(string path)
    {
        _gamePath = path;
        _game = null;
        _gameStatus = T("checking");
        _gameStatusOk = true;
        Rebuild();
        (_game, _gameStatus, _gameStatusOk) = await Check(path, DumpKind.Game);
        Rebuild();
    }

    private async void SetDlc(string path)
    {
        _dlcPath = path;
        _dlc = null;
        _dlcStatus = T("checking");
        _dlcStatusOk = true;
        Rebuild();
        (_dlc, _dlcStatus, _dlcStatusOk) = await Check(path, DumpKind.Dlc);
        Rebuild();
    }

    // ---------------------------------------------------------------- install

    private async Task RunInstall(PackageLayout package)
    {
        if (_game is null) { MessageBox.Show(this, T("select_dump"), Text); return; }
        string dir;
        try { dir = Path.GetFullPath(_installDir.Trim()); }
        catch { MessageBox.Show(this, T("err_not_found", _installDir), Text); return; }
        if (!Installer.IsUsableFolder(dir)) { MessageBox.Show(this, T("folder_not_empty", dir), Text); return; }

        var target = new InstallLayout(dir);
        var col = NewColumn();
        var step = Para(T("step_data"), true);
        var bar = new ProgressBar { Width = 700, Height = 22, Maximum = 1000, Margin = new Padding(0, 8, 0, 8) };
        var detail = Para("");
        var cancel = Btn(T("cancel"), (_, _) =>
        {
            if (MessageBox.Show(this, T("confirm_cancel"), Text, MessageBoxButtons.YesNo) == DialogResult.Yes) _installCancel?.Cancel();
        });
        cancel.Margin = new Padding(0, 8, 0, 0);
        col.Controls.AddRange(new Control[] { step, bar, detail, cancel });
        _body.Controls.Clear();
        _body.Controls.Add(col);
        _language.Enabled = false;

        _installCancel = new CancellationTokenSource();
        var progress = new Progress<InstallProgress>(p =>
        {
            bar.Value = Math.Clamp((int)(p.Fraction * 1000), 0, 1000);
            step.Text = T(p.StepKey);
            detail.Text = p.Detail ?? "";
        });
        try
        {
            await Installer.InstallAsync(new InstallRequest
            {
                Game = _game, Dlc = _dlc, Target = target, Package = package, DesktopShortcut = _shortcut,
            }, progress, _installCancel.Token);
            _state.InstallDir = target.Root;
            _state.Save();
            _installation = target;
            _forceSetup = false;
            _game = null;
            _dlc = null;
            Rebuild();
            if (MessageBox.Show(this, T("install_done"), Text, MessageBoxButtons.YesNo, MessageBoxIcon.Information) == DialogResult.Yes)
                Play();
        }
        catch (OperationCanceledException)
        {
            Rebuild();
        }
        catch (UserFacingException e)
        {
            MessageBox.Show(this, T("install_failed", T(e.Key, e.Args)), Text, MessageBoxButtons.OK, MessageBoxIcon.Error);
            Rebuild();
        }
        catch (Exception e)
        {
            MessageBox.Show(this, T("install_failed", e.Message), Text, MessageBoxButtons.OK, MessageBoxIcon.Error);
            Rebuild();
        }
        finally
        {
            _language.Enabled = true;
            _installCancel = null;
        }
    }

    protected override void OnFormClosing(FormClosingEventArgs e)
    {
        if (_installCancel is not null)
        {
            if (MessageBox.Show(this, T("confirm_cancel"), Text, MessageBoxButtons.YesNo) != DialogResult.Yes) { e.Cancel = true; return; }
            _installCancel.Cancel();
        }
        base.OnFormClosing(e);
    }

    // ---------------------------------------------------------------- installed page

    private void BuildInstalledPage(InstallLayout layout)
    {
        var col = NewColumn();
        col.Controls.Add(Para(T("installed_title"), true));
        col.Controls.Add(Para(T("installed_in", layout.Root)));
        int dlc = layout.DlcCount;
        col.Controls.Add(Para(dlc > 0 ? T("dlc_count", dlc) : T("dlc_none")));
        col.Controls.Add(Para(T("game_language")));

        var play = new Button
        {
            Text = T("play"), AutoSize = true, Font = new Font("Segoe UI Semibold", 14f),
            Padding = new Padding(32, 6, 32, 6), Margin = new Padding(0, 16, 0, 16),
        };
        play.Click += (_, _) => Play();
        col.Controls.Add(play);

        var row = new FlowLayoutPanel { AutoSize = true, Margin = new Padding(0) };
        var settings = Btn(T("settings"), (_, _) => { using var f = new SettingsForm(layout); f.ShowDialog(this); });
        settings.Margin = new Padding(0, 0, 6, 0);
        row.Controls.Add(settings);
        row.Controls.Add(Btn(T("texture_packs"), (_, _) => { using var f = new TexturePackForm(layout); f.ShowDialog(this); }));
        row.Controls.Add(Btn(T("add_dlc"), (_, _) => AddDlc(layout)));
        if (dlc > 0) row.Controls.Add(Btn(T("remove_dlc"), (_, _) => RemoveDlc(layout)));
        row.Controls.Add(Btn(T("open_folder"), (_, _) => Process.Start(new ProcessStartInfo { FileName = layout.Root, UseShellExecute = true })));
        if (PackageLayout.FromLauncher() is not null)
            row.Controls.Add(Btn(T("reinstall"), (_, _) => { _forceSetup = true; _installDir = layout.Root; Rebuild(); }));
        col.Controls.Add(row);
        _body.Controls.Add(col);
    }

    private void Play()
    {
        if (_installation is null) return;
        if (GameLauncher.IsRunning()) { MessageBox.Show(this, T("already_running"), Text); return; }
        try { GameLauncher.Start(_installation); }
        catch (Exception e) { MessageBox.Show(this, e.Message, Text, MessageBoxButtons.OK, MessageBoxIcon.Error); }
    }

    private async void AddDlc(InstallLayout layout)
    {
        var answer = MessageBox.Show(this, T("pick_dlc_kind"), Text, MessageBoxButtons.YesNoCancel);
        string? path = null;
        if (answer == DialogResult.Yes) PickWad(p => path = p);
        else if (answer == DialogResult.No) PickFolder(p => path = p);
        if (path is null) return;
        var (dump, status, ok) = await Check(path, DumpKind.Dlc);
        if (!ok || dump is null) { MessageBox.Show(this, status, Text, MessageBoxButtons.OK, MessageBoxIcon.Error); return; }
        UseWaitCursor = true;
        try
        {
            await Task.Run(() => Installer.InstallDlc(dump, layout));
            MessageBox.Show(this, T("dlc_done"), Text);
        }
        catch (Exception e) { MessageBox.Show(this, T("install_failed", e.Message), Text, MessageBoxButtons.OK, MessageBoxIcon.Error); }
        finally { UseWaitCursor = false; }
        Rebuild();
    }

    private void RemoveDlc(InstallLayout layout)
    {
        if (MessageBox.Show(this, T("confirm_remove_dlc"), Text, MessageBoxButtons.YesNo) != DialogResult.Yes) return;
        try { Installer.RemoveDlc(layout); }
        catch (Exception e) { MessageBox.Show(this, e.Message, Text, MessageBoxButtons.OK, MessageBoxIcon.Error); }
        Rebuild();
    }
}
