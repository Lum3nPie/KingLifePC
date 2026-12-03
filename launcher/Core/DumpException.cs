namespace KingLife.Launcher.Core;

/// <summary>An error to show the user: <see cref="Key"/> names a text of Ui.Strings, with its arguments.</summary>
internal sealed class UserFacingException : Exception
{
    public string Key { get; }
    public object[] Args { get; }

    public UserFacingException(string key, params object[] args) : base(key)
    {
        Key = key;
        Args = args;
    }
}
