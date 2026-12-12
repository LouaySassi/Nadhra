using System.Diagnostics;
using System.IO;
using System.Text;

namespace Nadhra.Dock;

public static class Sensor
{
    public static readonly string Python = Path.GetFullPath(@".venv\Scripts\python.exe");

    /// <summary>Runs one of Nadhra's scripts and hands over each line it prints. Returns its exit code, or kills it on stop.</summary>
    public static async Task<int> RunAsync(string script, IEnumerable<string> args, Action<string> onLine, CancellationToken stop = default)
    {
        // stdin and stderr stay on the terminal: the Tapra key prompt and the sensor's messages need them.
        var info = new ProcessStartInfo(File.Exists(Python) ? Python : "python") { UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, StandardOutputEncoding = Encoding.UTF8 };
        foreach (var arg in new[] { "-X", "utf8", "-u", script }.Concat(args)) info.ArgumentList.Add(arg);
        using var process = Process.Start(info)!;
        using var kill = stop.Register(() => { try { process.Kill(entireProcessTree: true); } catch (InvalidOperationException) { } }); // already gone
        while (await process.StandardOutput.ReadLineAsync() is { } line)
            if (!stop.IsCancellationRequested) onLine(line);
        await process.WaitForExitAsync();
        return process.ExitCode;
    }
}
