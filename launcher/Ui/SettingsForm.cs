using System.Globalization;
using KingLife.Launcher.Core;
using static KingLife.Launcher.Ui.Strings;

namespace KingLife.Launcher.Ui;

/// <summary>The main settings of the game, written to the installation's Config.toml (the game reads them at start).</summary>
internal sealed class SettingsForm : Form
{
    private readonly ConfigFile _config;
    private readonly ComboBox _fps = Combo(), _display = Combo(), _api = Combo(), _resolution = Combo(), _camera = Combo();
    private readonly CheckBox _vsync = new() { AutoSize = true }, _showFps = new() { AutoSize = true };
    private readonly TrackBar _volume = Slider(), _music = Slider();

    private static readonly int[] FpsValues = { 0, 30, 60, 90, 120 };
    private static readonly string[] DisplayValues = { "windowed", "borderless", "exclusive" };
    private static readonly string[] ApiValues = { "auto", "d3d12", "vulkan" };
    private static readonly double[] ResolutionValues = { 1, 1.5, 2, 3, 4, 5, 6, 8 };
    private static readonly string[] CameraValues = { "original", "modern" };

    private static ComboBox Combo() => new() { DropDownStyle = ComboBoxStyle.DropDownList, Width = 260 };
    private static TrackBar Slider() => new() { Minimum = 0, Maximum = 100, TickFrequency = 10, Width = 260 };

    public SettingsForm(InstallLayout layout)
    {
        _config = new ConfigFile(layout.ConfigFile);
        Text = T("settings_title");
        Font = new Font("Segoe UI", 10f);
        AutoScaleMode = AutoScaleMode.Dpi;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = MinimizeBox = false;
        StartPosition = FormStartPosition.CenterParent;
        AutoSize = true;
        AutoSizeMode = AutoSizeMode.GrowAndShrink;
        Padding = new Padding(16);

        _fps.Items.AddRange(FpsValues.Select(v => (object)(v == 0 ? T("s_auto_screen") : $"{v} FPS")).ToArray());
        _display.Items.AddRange(new object[] { T("s_windowed"), T("s_borderless"), T("s_exclusive") });
        _api.Items.AddRange(new object[] { T("s_auto"), "Direct3D 12", "Vulkan" });
        _resolution.Items.AddRange(ResolutionValues.Select(v => (object)(v.ToString(CultureInfo.CurrentCulture) + "×")).ToArray());
        _camera.Items.AddRange(new object[] { T("s_camera_original"), T("s_camera_modern") });

        _fps.SelectedIndex = Math.Max(0, Array.IndexOf(FpsValues, (int)(_config.GetNumber("video", "game_fps") ?? 0)));
        _display.SelectedIndex = Math.Max(0, Array.IndexOf(DisplayValues, _config.GetString("video", "display_mode") ?? "windowed"));
        _api.SelectedIndex = Math.Max(0, Array.IndexOf(ApiValues, _config.GetString("video", "graphics_api") ?? "auto"));
        _resolution.SelectedIndex = Math.Max(0, Array.IndexOf(ResolutionValues, _config.GetNumber("video", "resolution_multiplier") ?? 1));
        _camera.SelectedIndex = Math.Max(0, Array.IndexOf(CameraValues, _config.GetString("camera", "mode") ?? "original"));
        _vsync.Checked = _config.GetBool("video", "vsync") ?? false;
        _showFps.Checked = _config.GetBool("video", "show_fps") ?? true;
        _volume.Value = Percent(_config.GetNumber("audio", "volume"));
        _music.Value = Percent(_config.GetNumber("audio", "music_volume"));

        var grid = new TableLayoutPanel { AutoSize = true, ColumnCount = 2, Dock = DockStyle.Top };
        void Row(string label, Control control)
        {
            grid.Controls.Add(new Label { Text = label, AutoSize = true, Anchor = AnchorStyles.Left, Margin = new Padding(0, 6, 16, 6) });
            control.Margin = new Padding(0, 4, 0, 4);
            grid.Controls.Add(control);
        }
        Row(T("s_frame_rate"), _fps);
        Row(T("s_display"), _display);
        Row(T("s_api"), _api);
        Row(T("s_resolution"), _resolution);
        Row(T("s_vsync"), _vsync);
        Row(T("s_show_fps"), _showFps);
        Row(T("s_camera"), _camera);
        Row(T("s_volume"), _volume);
        Row(T("s_music"), _music);

        var note = new Label { Text = T("s_note"), AutoSize = true, MaximumSize = new Size(520, 0), Margin = new Padding(0, 12, 0, 12) };
        var save = new Button { Text = T("save"), AutoSize = true, DialogResult = DialogResult.OK };
        var cancel = new Button { Text = T("cancel"), AutoSize = true, DialogResult = DialogResult.Cancel };
        save.Click += (_, _) => Save();
        AcceptButton = save;
        CancelButton = cancel;
        var buttons = new FlowLayoutPanel { AutoSize = true, FlowDirection = FlowDirection.RightToLeft, Dock = DockStyle.Top };
        buttons.Controls.Add(cancel);
        buttons.Controls.Add(save);

        var column = new FlowLayoutPanel { FlowDirection = FlowDirection.TopDown, AutoSize = true, WrapContents = false };
        column.Controls.Add(grid);
        column.Controls.Add(note);
        column.Controls.Add(buttons);
        Controls.Add(column);
    }

    private static int Percent(double? value) => (int)Math.Round(Math.Clamp(value ?? 1.0, 0, 1) * 100);

    private void Save()
    {
        _config.SetNumber("video", "game_fps", FpsValues[_fps.SelectedIndex]);
        _config.SetString("video", "display_mode", DisplayValues[_display.SelectedIndex]);
        _config.SetString("video", "graphics_api", ApiValues[_api.SelectedIndex]);
        _config.SetRaw("video", "resolution_multiplier", ResolutionValues[_resolution.SelectedIndex].ToString("0.0", CultureInfo.InvariantCulture));
        _config.SetBool("video", "vsync", _vsync.Checked);
        _config.SetBool("video", "show_fps", _showFps.Checked);
        _config.SetString("camera", "mode", CameraValues[_camera.SelectedIndex]);
        _config.SetRaw("audio", "volume", (_volume.Value / 100.0).ToString("0.0#", CultureInfo.InvariantCulture));
        _config.SetRaw("audio", "music_volume", (_music.Value / 100.0).ToString("0.0#", CultureInfo.InvariantCulture));
        try { _config.Save(); }
        catch (Exception e) { MessageBox.Show(this, e.Message, Text, MessageBoxButtons.OK, MessageBoxIcon.Error); }
    }
}
