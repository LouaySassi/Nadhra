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
        if(args is ["--export-icon",var path]) { IrisIcon.Export(path); return; }
        if(args.Length>=2 && args[0]=="--render") { new Application();new Bar().Snapshot(args[1],args.ElementAtOrDefault(2));return; }
        using var single = new System.Threading.Mutex(true, @"Local\NadhraDock", out bool first);
        if (!first) return;
        for (DirectoryInfo? dir = new(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
            if (File.Exists(Path.Combine(dir.FullName,"core.py"))) { Directory.SetCurrentDirectory(dir.FullName); break; }
        var app = new Application { ShutdownMode = ShutdownMode.OnExplicitShutdown };
        app.Startup += async (_, _) =>
        {
            try
            {
                bool widget = args.Length == 0 || args[0]=="bar";
                if (widget)
                {
                    if (args.Length > 1) args=args[1..];
                    else
                    {
                        var profile=SavedArgs();
                        int index=profile is null ? -1 : Array.IndexOf(profile,"--sensitivity");
                        string speed=index>=0 && index+1<profile!.Length ? profile[index+1] : "1.0";
                        args=["head","--mouth","--sensitivity",speed];
                    }
                    var bar=new Bar();
                    bar.Closed += (_,_)=>app.Shutdown();
                    bar.Show();
                    await bar.Run(args);
                    return;
                }
                if (args[0] == "onboarding")
                {
                    var result = await new OnboardingWindow().RunAsync(args.Contains("gaze"), args.Skip(1).Where(arg => arg != "gaze").ToArray());
                    if (result is null) { Console.WriteLine("Setup ended before anything was turned on. Run .\\dock.cmd to try again."); app.Shutdown(); return; }
                    File.WriteAllText(Profile, JsonSerializer.Serialize(result, new JsonSerializerOptions { WriteIndented = true }));
                    args = result.Args;
                }
                await ListenAsync(args);
            }
            catch (Exception error) { MessageBox.Show(error.Message,"Nadhra"); app.Shutdown(1); }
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
