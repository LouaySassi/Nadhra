using System.Text.Json;

namespace Nadhra.Dock;

public enum Mood { Idle, Listening, Done, Trouble }

/// <summary>What the dock shows. core.py decides it; the dock only draws it.</summary>
public sealed record DockState(string Text, Mood Mood)
{
    /// <summary>The state a line from core.py carries, or null when the line is not for the dock.</summary>
    public static DockState? From(string line)
    {
        try
        {
            using var json = JsonDocument.Parse(line);
            var root = json.RootElement;
            return root.GetProperty("type").GetString() == "dock"
                ? new(root.GetProperty("text").GetString()!, Enum.Parse<Mood>(root.GetProperty("mood").GetString()!, ignoreCase: true))
                : null;
        }
        catch (Exception error) when (error is JsonException or InvalidOperationException or KeyNotFoundException) { return null; }
    }

    public static void Check()
    {
        void Same(string line, DockState? expected)
        {
            if (From(line) != expected) throw new InvalidOperationException($"{line} gave {From(line)}, expected {expected}");
        }
        Same("""{"v":1,"type":"dock","t_ms":1,"text":"Listening…","mood":"listening"}""", new("Listening…", Mood.Listening));
        Same("""{"v":1,"type":"ready","t_ms":1,"source":"voice"}""", null);
        Same("not json", null);
        Same("[1]", null);
    }
}
