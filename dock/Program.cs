using System.IO;
using System.Text.Json;
using System.Windows;

namespace Nadhra.Dock;

public static class Program
{
    private const string Profile = "profile.json";

    [STAThread]
    public static void Main(string[] args)
    {
        if (args is ["--check"]) { DockState.Check(); PointerTest.Check(); VoiceTest.Check(); Console.WriteLine("ok"); return; }
        var app = new Application { ShutdownMode = ShutdownMode.OnExplicitShutdown };
        app.Startup += async (_, _) =>
        {
            try
            {
                if (args.Length == 0) args = SavedArgs() ?? ["onboarding"];
                if (args[0] == "onboarding")
                {
                    var result = await new OnboardingWindow().RunAsync(args.Contains("gaze"), args.Skip(1).Where(arg => arg != "gaze").ToArray());
                    if (result is null) { Console.WriteLine("Setup ended before anything was turned on. Run .\\dock.cmd to try again."); app.Shutdown(); return; }
                    File.WriteAllText(Profile, JsonSerializer.Serialize(result, new JsonSerializerOptions { WriteIndented = true }));
                    args = result.Args;
                }
                await ListenAsync(args);
            }
            catch (Exception error) { Console.Error.WriteLine(error.Message); app.Shutdown(1); }
        };
        app.Run();
    }

    /// <summary>Runs Nadhra Core and shows what it says until it exits.</summary>
    private static async Task ListenAsync(string[] args)
    {
        var dock = new NotchWindow();
        dock.Show();
        await Sensor.RunAsync("core.py", args, line => { if (DockState.From(line) is { } state) dock.Show(state); });
        await Task.Delay(NotchWindow.ResultTime); // leave the last result readable
        dock.Show(new("Listening stopped", Mood.Trouble));
    }

    private static string[]? SavedArgs()
    {
        try { return JsonSerializer.Deserialize<OnboardingResult>(File.ReadAllText(Profile)) is { Args.Length: > 0 } saved ? saved.Args : null; }
        catch (Exception error) when (error is IOException or JsonException) { return null; } // not set up yet
    }
}
