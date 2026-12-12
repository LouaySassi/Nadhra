using System.Text.Json;

namespace Nadhra.Dock;

/// <summary>What onboarding measured, and the core.py arguments that follow from it.</summary>
public sealed record OnboardingResult(string[] Args, string Pointer, int PointerHits, double Sensitivity, double? PointerErrorPixels, int VoiceCorrect, int VoiceFirstTry, int VoiceWrong, double? VoiceDelayMs, string? LongRequestHeard);

/// <summary>
/// Nine targets, scored on the first attempt. Head: aim, then hold the mouth open. Gaze: look, and the settled position counts.
/// Eight of them lie between EyeTrax's calibration points, so a gaze score is not just the model repeating its training.
/// </summary>
public sealed class PointerTest(bool gaze)
{
    public const double Radius = .045; // of the screen's width
    public const int Needed = 7;
    private const long Settle = 1000, Look = 2500, Timeout = 12000;
    public static readonly (double X, double Y)[] Targets = new[] { (1, 1), (0, 0), (2, 2), (0, 2), (2, 0), (1, 0), (1, 2), (0, 1), (2, 1) }.Select(cell => ((2 * cell.Item1 + 1) / 6d, (2 * cell.Item2 + 1) / 6d)).ToArray();

    private readonly List<(double X, double Y)> _samples = [];
    private readonly List<double> _errors = [];
    private double _width = 1, _height = 1;
    private long? _since;
    private bool _reached;

    public int Index { get; private set; }
    public int Hits { get; private set; }
    public int Unreached { get; private set; }
    public bool LastHit { get; private set; }
    public (double X, double Y)? Pointer { get; private set; }
    public bool Done => Index == Targets.Length;
    public bool Passed => Hits >= Needed;
    public double? ErrorPixels => _errors.Count == 0 ? null : Median(_errors);

    /// <summary>The sensitivity to try next, or null when this one is good: rings out of reach need more, overshooting needs less.</summary>
    public double? Retry(double sensitivity) => Unreached > 0 ? Math.Min(3, Math.Round(sensitivity * 1.3, 2)) : Passed ? null : Math.Max(.5, Math.Round(sensitivity * .8, 2));

    /// <summary>Takes one event. True when it finished the current target.</summary>
    public bool Feed(JsonElement e)
    {
        if (Done) return false;
        var type = e.GetProperty("type").GetString();
        if (type == "gesture" && !gaze && _since is not null) return Finish((e.GetProperty("x").GetDouble(), e.GetProperty("y").GetDouble()));
        if (type != "gaze") return false;
        _width = e.GetProperty("width").GetDouble(); _height = e.GetProperty("height").GetDouble();
        var now = e.GetProperty("capture_ms").GetInt64();
        (double X, double Y)? point = e.GetProperty("x").ValueKind == JsonValueKind.Null ? null : (e.GetProperty("x").GetDouble(), e.GetProperty("y").GetDouble());
        Pointer = point is { } p ? (p.X / _width, p.Y / _height) : null;
        if (_since is null) { if (point is null) return false; _since = now; }
        if (point is { } at)
        {
            _reached |= Error(at) <= Radius * _width;
            if (now - _since >= Settle && e.GetProperty("stable").GetBoolean()) _samples.Add(at);
        }
        if (now - _since < (gaze ? Look : Timeout)) return false;
        return Finish(gaze && _samples.Count >= 5 ? (Median(_samples.Select(s => s.X)), Median(_samples.Select(s => s.Y))) : null);
    }

    private double Error((double X, double Y) at) => Math.Sqrt(Math.Pow(at.X - Targets[Index].X * _width, 2) + Math.Pow(at.Y - Targets[Index].Y * _height, 2));

    private bool Finish((double X, double Y)? at)
    {
        LastHit = at is { } chosen && Error(chosen) <= Radius * _width;
        if (at is { } point) _errors.Add(Error(point));
        if (LastHit) Hits++; else if (!_reached) Unreached++;
        Index++; _since = null; _reached = false; _samples.Clear();
        return true;
    }

    private static double Median(IEnumerable<double> values) { var sorted = values.Order().ToArray(); return sorted[sorted.Length / 2]; }

    public static void Check()
    {
        long now = 0;
        JsonElement Gaze(double? x, double y) => JsonSerializer.SerializeToElement(new { type = "gaze", capture_ms = now += 33, x, y, stable = true, width = 1920, height = 1080 });
        JsonElement Open(double x, double y) => JsonSerializer.SerializeToElement(new { type = "gesture", x, y });
        void Is(bool ok, string what) { if (!ok) throw new InvalidOperationException("Pointer test: " + what); }

        var head = new PointerTest(gaze: false);
        Is(!head.Feed(Gaze(null, 0)) && !head.Feed(Open(960, 540)), "nothing counts before tracking starts");
        foreach (var (x, y) in Targets) { head.Feed(Gaze(x * 1920, y * 1080)); Is(head.Feed(Open(x * 1920 + 20, y * 1080)) && head.LastHit, "a close hold is a hit"); }
        Is(head is { Done: true, Hits: 9, Unreached: 0 } && head.Retry(1) is null, "nine hits need no retry");

        var far = new PointerTest(gaze: false);
        while (!far.Done) far.Feed(Gaze(960, 540));
        Is(far is { Hits: 0, Unreached: 8 } && far.Retry(1) == 1.3, "rings out of reach raise the sensitivity");

        var wild = new PointerTest(gaze: false);
        foreach (var (x, y) in Targets) { wild.Feed(Gaze(x * 1920, y * 1080)); wild.Feed(Open(x * 1920 + 200, y * 1080)); }
        Is(wild is { Hits: 0, Unreached: 0 } && wild.Retry(1) == .8, "overshooting lowers the sensitivity");

        var eyes = new PointerTest(gaze: true);
        while (!eyes.Done) eyes.Feed(Gaze(Targets[eyes.Index].X * 1920 + (eyes.Index < 4 ? 30 : 300), Targets[eyes.Index].Y * 1080));
        Is(eyes is { Hits: 4, Passed: false } && Math.Round(eyes.ErrorPixels!.Value) == 300, "gaze is scored on where it settles");
    }
}

/// <summary>Each command up to three times, then one longer request, which is only transcribed here and never carried out.</summary>
public sealed class VoiceTest
{
    public const int Needed = 5, Tries = 3, TaskWords = 3; // TaskWords as in core.py
    public static readonly (string? Intent, string Meaning, string Derja, string French)[] Phrases =
    [
        ("select", "Click", "اختار", "clique"), ("down", "Page down", "اهبط", "descends"), ("up", "Page up", "اطلع", "monte"),
        ("back", "Go back", "ارجع", "retour"), ("pause", "Pause Nadhra", "وقف", "pause"), ("resume", "Resume, or say yes", "كمل", "continue"),
        (null, "A longer request for the assistant. It is only written down now, not carried out.", "حل الدرس متاع البيولوجيا", "ouvre mon cours de biologie")
    ];

    private readonly List<double> _delays = [];
    private int _silent;

    public int Index { get; private set; }
    public int Attempt { get; private set; } = 1;
    public bool?[] Results { get; } = new bool?[Phrases.Length];
    public int FirstTry { get; private set; }
    public int Wrong { get; private set; }
    public bool Listening { get; private set; }
    public string? Heard { get; private set; }
    public string? LongRequest { get; private set; }
    public bool Done => Index == Phrases.Length;
    public int Correct => Results.SkipLast(1).Count(result => result == true);
    /// <summary>The word that stops Nadhra has to work, whatever the score.</summary>
    public bool PauseWorks => Results[Array.FindIndex(Phrases, phrase => phrase.Intent == "pause")] == true;
    public bool Passed => PauseWorks && Correct >= Needed && Wrong <= 1;
    public double? DelayMs => _delays.Count == 0 ? null : _delays.Average();

    public void Feed(JsonElement e)
    {
        var type = e.GetProperty("type").GetString();
        if (Done || type is not ("speech_start" or "intent" or "reject" or "reset")) return;
        Listening = type == "speech_start";
        if (type is not ("intent" or "reject")) return;
        _silent = 0;
        Heard = e.GetProperty("text").GetString()!;
        var intent = e.GetProperty("intent").GetString();
        _delays.Add(e.GetProperty("delay_ms").GetDouble());
        var expected = Phrases[Index].Intent;
        var right = expected is null ? intent is null && Heard.Split(' ', StringSplitOptions.RemoveEmptyEntries).Length >= TaskWords : intent == expected;
        if (right && expected is null) LongRequest = Heard;
        if (right && expected is not null && Attempt == 1) FirstTry++;
        if (!right && expected is not null && intent is not null) Wrong++;
        if (right || Attempt == Tries) Next(right); else Attempt++;
    }

    /// <summary>Nobody spoke for a while. Twice in a row means voice is not wanted, so the rest is skipped.</summary>
    public void Silence()
    {
        if (Done) return;
        Heard = null; Listening = false;
        if (++_silent == 2) Index = Phrases.Length; else Next(false);
    }

    private void Next(bool right) { Results[Index++] = right; Attempt = 1; }

    public static void Check()
    {
        JsonElement Said(string? intent, string text) => JsonSerializer.SerializeToElement(new { type = intent is null ? "reject" : "intent", intent, text, delay_ms = 400 });
        void Is(bool ok, string what) { if (!ok) throw new InvalidOperationException("Voice test: " + what); }

        var good = new VoiceTest();
        good.Feed(Said(null, "اخت"));
        foreach (var phrase in Phrases) good.Feed(Said(phrase.Intent, phrase.Derja));
        Is(good is { Done: true, Passed: true, Correct: 6, FirstTry: 5, Wrong: 0, DelayMs: 400d, LongRequest: not null }, "a second try still passes");

        var unstoppable = new VoiceTest();
        foreach (var phrase in Phrases) for (var i = 0; i < (phrase.Intent == "pause" ? Tries : 1); i++) unstoppable.Feed(Said(phrase.Intent == "pause" ? null : phrase.Intent, phrase.Derja));
        Is(unstoppable is { Done: true, Correct: 5, Passed: false }, "voice stays off when pause is not understood");

        var bad = new VoiceTest();
        for (var i = 0; i < 3 * Phrases.Length; i++) bad.Feed(Said("down", "اهبط"));
        Is(bad is { Done: true, Passed: false, Correct: 1, LongRequest: null } && bad.Wrong > 1, "wrong commands fail");

        var quiet = new VoiceTest();
        quiet.Silence(); Is(!quiet.Done, "one silence only skips a phrase");
        quiet.Feed(Said("down", "اهبط")); quiet.Silence(); quiet.Silence();
        Is(quiet is { Done: true, Passed: false }, "two silences in a row end the test");
    }
}
