using System.IO;
using System.Text.Json;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Documents;
using System.Windows.Input;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Shapes;
using System.Windows.Threading;

namespace Nadhra.Dock;

/// <summary>Hands-free setup on the real sensors. Every step moves on by itself; Esc leaves.</summary>
public sealed class OnboardingWindow : Window
{
    private static readonly Brush Muted = Solid(165, 165, 175), Green = Solid(60, 215, 130), Orange = Solid(255, 150, 40), Accent = Solid(80, 220, 200), Faint = Solid(95, 95, 108);
    private static readonly string[] Steps = ["Check", "Pointer", "Voice", "Result"];

    private readonly CancellationTokenSource _closed = new();
    private readonly Canvas _canvas = new();
    private readonly TextBlock _steps = new() { FontSize = 16, HorizontalAlignment = HorizontalAlignment.Center, VerticalAlignment = VerticalAlignment.Top, Margin = new(0, 28, 0, 0) };
    private readonly TextBlock _title = Line(44, Brushes.White), _body = Line(22, Muted), _note = Line(22, Muted);
    private readonly StackPanel _card;
    private readonly Ellipse _target = new() { StrokeThickness = 6, Stroke = Accent, Visibility = Visibility.Hidden };
    private readonly Ellipse _pointer = new() { Width = 28, Height = 28, Fill = Brushes.White, Visibility = Visibility.Hidden };

    public OnboardingWindow()
    {
        Title = "Nadhra setup";
        WindowStyle = WindowStyle.None; ResizeMode = ResizeMode.NoResize; WindowState = WindowState.Maximized; Topmost = true;
        Background = Solid(3, 3, 5); Cursor = Cursors.None;
        FontFamily = Program.Font;
        _card = new StackPanel { VerticalAlignment = VerticalAlignment.Center, HorizontalAlignment = HorizontalAlignment.Center, MaxWidth = 1100 };
        foreach (var line in new[] { _title, _body, _note }) _card.Children.Add(line);
        _canvas.Children.Add(_target); _canvas.Children.Add(_pointer);
        var root = new Grid();
        root.Children.Add(_card); root.Children.Add(_canvas); root.Children.Add(_steps);
        root.Children.Add(new TextBlock { Text = "Esc to leave", Foreground = Muted, FontSize = 14, HorizontalAlignment = HorizontalAlignment.Center, VerticalAlignment = VerticalAlignment.Bottom, Margin = new(0, 0, 0, 20) });
        Content = root;
        KeyDown += (_, e) => { if (e.Key == Key.Escape) Close(); };
        Closed += (_, _) => _closed.Cancel();
        // On a PC with two graphics cards, hardware drawing left this full-screen window empty. The transparent windows are not affected.
        SourceInitialized += (_, _) => ((HwndSource)PresentationSource.FromVisual(this)).CompositionTarget.RenderMode = RenderMode.SoftwareOnly;
    }

    /// <summary>Runs every test. Null when the user left or nothing worked well enough to start Nadhra.</summary>
    public async Task<OnboardingResult?> RunAsync(bool gaze, string[] voiceArgs)
    {
        Show();
        try
        {
            var welcome=new Iris { Width=108, Height=88, Margin=new(0,0,0,12) };
            welcome.Show(Expression.Happy);
            _card.Children.Insert(0,welcome);
            Say(0, "Welcome to Nadhra", "This sets up and tests your pointer and your voice. It takes about three minutes and needs no hands.");
            await Pause(5);
            _card.Children.Remove(welcome);
            if (await CheckAsync() is { } problem) { Say(0, "Setup cannot continue", problem, Orange); await Pause(12); return null; }
            var (pointer, sensitivity) = await PointerAsync(gaze);
            var voice = await VoiceAsync(voiceArgs);

            var commands = new List<string[]>();
            if (pointer.Passed && (!gaze || voice.Passed)) commands.Add(gaze ? ["gaze", "--saved"] : ["head", "--mouth", "--sensitivity", FormattableString.Invariant($"{sensitivity}")]);
            if (voice.Passed) commands.Add(["voice", .. voiceArgs]);
            await ResultAsync(gaze, pointer, sensitivity, voice, commands.Count > 0);
            return commands.Count == 0 ? null : new(commands.Aggregate((all, next) => [.. all, "+", .. next]), gaze ? "gaze" : "head",
                pointer.Hits, sensitivity, pointer.ErrorPixels, voice.Correct, voice.FirstTry, voice.Wrong, voice.DelayMs, voice.LongRequest);
        }
        catch (OperationCanceledException) { return null; }
        finally { Close(); }
    }

    private async Task<string?> CheckAsync()
    {
        if (!File.Exists(Sensor.Python)) return "The models are not installed yet. Run setup.cmd in the Nadhra folder, then start again.";
        Say(0, "Checking the models", "Loading face tracking and speech recognition…");
        var loaded = new List<string?>();
        await Sensor.RunAsync("inputs.py", ["check"], line => { if (Parse(line) is { } e && e.GetProperty("type").GetString() == "check") loaded.Add(e.GetProperty("source").GetString()); }, _closed.Token);
        _closed.Token.ThrowIfCancellationRequested();
        return !loaded.Contains("gaze") ? "Face tracking did not load. Run setup.cmd again; the terminal shows the error."
            : !loaded.Contains("voice") ? "Speech recognition did not load. Run setup.cmd again; the terminal shows the error." : null;
    }

    // Pointer: calibrate, test on nine rings, and for the head adjust the sensitivity and repeat if needed.

    private async Task<(PointerTest, double)> PointerAsync(bool gaze)
    {
        var sensitivity = 1d;
        (PointerTest Test, double Sensitivity)? best = null;
        for (var round = 1; ; round++)
        {
            if (gaze) Say(1, "Follow the green dots with your eyes", "Keep your head still. Nine dots teach Nadhra your eyes, then nine rings test what it learned.");
            else if (round == 1) Say(1, "Move your head to aim", "Put the white dot inside each ring, then hold your mouth open until the next ring appears. Close it again before the next one.");
            else Say(1, "Once more, adjusted for you", "The last round was too hard to aim, so the pointer now " + (sensitivity > best!.Value.Sensitivity ? "reaches further." : "moves more gently."));
            await Pause(gaze || round == 1 ? 8 : 4);
            if (!gaze) Say(1, "Look at the middle of the screen", "Sit comfortably and stay still while Nadhra finds your face.");
            var test = await PointerRoundAsync(gaze, gaze ? ["gaze"] : ["head", "--mouth", "--sensitivity", FormattableString.Invariant($"{sensitivity}")]);
            if (best is null || test.Hits > best.Value.Test.Hits) best = (test, sensitivity);
            if (gaze || round == 3 || !test.Done || test.Retry(sensitivity) is not { } next || next == sensitivity) return best.Value;
            sensitivity = next;
        }
    }

    private async Task<PointerTest> PointerRoundAsync(bool gaze, string[] args)
    {
        var test = new PointerTest(gaze);
        using var stop = CancellationTokenSource.CreateLinkedTokenSource(_closed.Token);
        // Without a face there are events but no pointer, so waiting needs its own limit.
        var noFace = new DispatcherTimer { Interval = TimeSpan.FromSeconds(30) };
        noFace.Tick += (_, _) => stop.Cancel();
        if (gaze) Hide(); else noFace.Start(); // EyeTrax calibrates in its own full-screen window
        try
        {
            await Sensor.RunAsync("inputs.py", args, line =>
            {
                if (Parse(line) is not { } e) return;
                if (!IsVisible) { Show(); Activate(); }
                var finished = test.Feed(e);
                if (test.Pointer is not null) noFace.Stop();
                if (!noFace.IsEnabled) noFace.Start();
                if (test.Done) { stop.Cancel(); return; }
                if (test.Pointer is null && test.Index == 0) return;
                Draw(test);
                if (finished) { _note.Text = test.LastHit ? "Hit" : "Missed"; _note.Foreground = test.LastHit ? Green : Orange; }
            }, stop.Token);
        }
        finally { noFace.Stop(); _target.Visibility = _pointer.Visibility = Visibility.Hidden; _card.VerticalAlignment = VerticalAlignment.Center; }
        _closed.Token.ThrowIfCancellationRequested();
        if (!IsVisible) Show();
        if (!test.Done)
        {
            Say(1, "The pointer test stopped", test.Index == 0 ? "No face was found. Check the light and that no other application uses the camera." : "Your face was out of view for too long, or the camera stopped.", Orange);
            await Pause(6);
        }
        return test;
    }

    private void Draw(PointerTest test)
    {
        if (_target.Visibility != Visibility.Visible)
        {
            Say(1, "", ""); // the count and the result sit between the first two rows of rings
            _card.VerticalAlignment = VerticalAlignment.Top; _card.Margin = new(0, ActualHeight * .29, 0, 0);
            _target.Visibility = Visibility.Visible;
        }
        _body.Text = $"{test.Index + 1} of {PointerTest.Targets.Length}";
        _target.Width = _target.Height = 2 * PointerTest.Radius * ActualWidth;
        Place(_target, PointerTest.Targets[test.Index]);
        _pointer.Visibility = test.Pointer is null ? Visibility.Hidden : Visibility.Visible;
        if (test.Pointer is { } at) Place(_pointer, at);
    }

    private void Place(Ellipse shape, (double X, double Y) at)
    {
        Canvas.SetLeft(shape, at.X * ActualWidth - shape.Width / 2); Canvas.SetTop(shape, at.Y * ActualHeight - shape.Height / 2);
    }

    private async Task<VoiceTest> VoiceAsync(string[] args)
    {
        var test = new VoiceTest();
        Say(2, "Now your voice", "Say each phrase once in Derja or French. Stay silent to skip voice.");
        _note.Text = args.Contains("--tapra") ? "Tapra sends detected speech online and uses credits." : "Speech stays on this PC.";
        await Pause(6);
        Say(2, "Quiet, please", "Measuring the noise in the room…");
        using var stop = CancellationTokenSource.CreateLinkedTokenSource(_closed.Token);
        var silence = new DispatcherTimer { Interval = TimeSpan.FromSeconds(12) };
        void Next() { if (test.Done) stop.Cancel(); else Draw(test); }
        silence.Tick += (_, _) => { test.Silence(); Next(); };
        try
        {
            await Sensor.RunAsync("inputs.py", ["voice", .. args], line =>
            {
                // The sound level arrives all the time, so it must not count as speaking.
                if (Parse(line) is not { } e || e.GetProperty("type").GetString() is "audio_level" or "mic_signal") return;
                silence.Stop(); silence.Start();
                test.Feed(e); Next();
            }, stop.Token);
        }
        finally { silence.Stop(); }
        _closed.Token.ThrowIfCancellationRequested();
        if (!test.Done) { Say(2, "The voice test stopped", "Check that a microphone is connected and allowed. The terminal shows the error.", Orange); await Pause(6); }
        return test;
    }

    private void Draw(VoiceTest test)
    {
        var (_, meaning, derja, french) = VoiceTest.Phrases[test.Index];
        Say(2, $"{derja}\n{french}", $"{meaning}\n{test.Index + 1} of {VoiceTest.Phrases.Length}" + (test.Attempt > 1 ? $", try {test.Attempt} of {VoiceTest.Tries}" : ""));
        if (test.Listening) { _note.Text = "Listening…"; _note.Foreground = Accent; return; }
        if (test.Heard is not { } heard) return;
        var right = test.Attempt == 1 && test.Results[test.Index - 1] == true;
        _note.Text = $"{(right ? "Understood" : "Not understood")}: {(heard.Length == 0 ? "nothing clear" : heard)}";
        _note.Foreground = right ? Green : Orange;
    }

    private async Task ResultAsync(bool gaze, PointerTest pointer, double sensitivity, VoiceTest voice, bool usable)
    {
        Say(3, usable ? "Nadhra is ready" : "Not ready yet", "");
        void Row(bool ok, string text) => _body.Inlines.Add(new Run((ok ? "On: " : "Off: ") + text + "\n") { Foreground = ok ? Green : Orange });
        Row(pointer.Passed, $"{(gaze ? "eye" : "head")} pointer, {pointer.Hits} of 9 rings ({PointerTest.Needed} needed)"
            + (pointer.ErrorPixels is { } error ? $", usually {error:0} pixels off" : "") + (gaze ? ", clicks by voice only" : $", sensitivity {sensitivity:0.##}"));
        Row(voice.Passed, $"voice, {voice.Correct} of 6 commands ({VoiceTest.Needed} needed), {voice.FirstTry} on the first try, {voice.Wrong} mistaken for another" + (voice.Correct >= VoiceTest.Needed && !voice.PauseWorks ? ", but pause must work" : ""));
        var missed = VoiceTest.Phrases.Zip(voice.Results).SkipLast(1).Where(pair => pair.Second != true).Select(pair => pair.First.Derja).ToArray();
        if (voice.Correct > 0 && missed.Length > 0) _body.Inlines.Add($"Commands to practise: {string.Join(" · ", missed)}\n");
        Row(voice is { Passed: true, LongRequest: not null }, voice.LongRequest is { } request ? $"longer requests, heard “{request}”" : "longer requests, not understood");
        _note.Foreground = Brushes.White;
        _note.Text = !usable ? "Try again with even light on your face, a quieter room or a closer microphone."
            : pointer.Passed ? "The bar opens now and Nadhra is on. Its pause button, or F8, stops it at any time."
            : "The bar opens now, paused. To begin, say كمل or press F8.";
        await Pause(20);
    }

    private void Say(int step, string title, string body, Brush? color = null)
    {
        _steps.Inlines.Clear();
        for (var i = 0; i < Steps.Length; i++) _steps.Inlines.Add(new Run((i > 0 ? "      " : "") + Steps[i]) { Foreground = i == step ? Brushes.White : i < step ? Green : Faint });
        _card.Margin = new(0);
        _title.Text = title; _title.Foreground = color ?? Brushes.White;
        _title.Visibility = title.Length == 0 ? Visibility.Collapsed : Visibility.Visible;
        _body.Text = body; _note.Text = "";
    }

    private Task Pause(double seconds) => Task.Delay(TimeSpan.FromSeconds(seconds), _closed.Token);

    private static JsonElement? Parse(string line)
    {
        try { return JsonDocument.Parse(line).RootElement; }
        catch (JsonException) { return null; }
    }

    private static TextBlock Line(double size, Brush color) => new() { FontSize = size, Foreground = color, FontWeight = FontWeights.SemiBold, TextAlignment = TextAlignment.Center, TextWrapping = TextWrapping.Wrap, Margin = new(0, 0, 0, 22) };

    private static SolidColorBrush Solid(byte r, byte g, byte b) => new(Color.FromRgb(r, g, b));
}
