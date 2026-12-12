using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Threading;

namespace Nadhra.Dock;

public partial class Bar : Window
{
    private Process? core;
    private readonly DispatcherTimer timer = new() { Interval = TimeSpan.FromSeconds(2) };
    private string mode="starting", camera="off", voice="off", tier="local", source="head";
    private bool mouth;
    private double speed=1;
    private DockState? notice;
    private bool ended;

    public Bar()
    {
        InitializeComponent();
        Top=SystemParameters.WorkArea.Top;
        SizeChanged += (_,_) => Left=SystemParameters.WorkArea.Left+(SystemParameters.WorkArea.Width-ActualWidth)/2;
        if (SystemParameters.WorkArea.Width<720)
            Layout.LayoutTransform=new ScaleTransform(SystemParameters.WorkArea.Width/720,SystemParameters.WorkArea.Width/720);
        SourceInitialized += (_,_) => {
            var handle=new WindowInteropHelper(this).Handle;
            SetWindowLongPtr(handle,-20,GetWindowLongPtr(handle,-20)|0x08000000);
        };
        timer.Tick += (_,_) => {timer.Stop();notice=null; Render();};
        Closing += (_,_) => {
            timer.Stop();
            if(core is {HasExited:false}) {
                try { core.Kill(entireProcessTree:true); } catch(InvalidOperationException) {}
            }
        };
        Render();
    }

    public async Task Run(string[] args)
    {
        if (!File.Exists(Sensor.Python)) throw new FileNotFoundException("Run setup.cmd in Nadhra first.");
        var psi=new ProcessStartInfo(Sensor.Python) {
            UseShellExecute=false,CreateNoWindow=true,RedirectStandardInput=true,
            RedirectStandardOutput=true,StandardOutputEncoding=Encoding.UTF8,
            RedirectStandardError=true,StandardErrorEncoding=Encoding.UTF8
        };
        foreach(var arg in new[]{"-X","utf8","-u","core.py","--bar"}.Concat(args)) psi.ArgumentList.Add(arg);
        core=Process.Start(psi)!;
        core.ErrorDataReceived += (_,e) => {
            if(e.Data is { } line && (line.StartsWith("Set TAPRA_API_KEY") || line.StartsWith("Transcription failed") || line.Contains("F8 is already taken")))
                Dispatcher.BeginInvoke(new Action(()=>Notify(new(line.StartsWith("Set TAPRA")?"Add TAPRA_API_KEY to .env":line.StartsWith("Transcription")?"Voice failed. Check your connection and credits.":"F8 unavailable. Use Pause.",Mood.Trouble))));
        };
        core.BeginErrorReadLine();
        while(await core.StandardOutput.ReadLineAsync() is { } line) {
            if(DockState.From(line) is { } message) { Notify(message); continue; }
            using var doc=JsonDocument.Parse(line);
            var e=doc.RootElement;
            if(e.GetProperty("type").GetString()!="controls")continue;
            string Field(string key)=>e.GetProperty(key).GetString()!;
            mode=Field("mode");camera=Field("camera");voice=Field("voice");tier=Field("tier");source=Field("source");
            speed=e.GetProperty("speed").GetDouble();mouth=e.GetProperty("mouth").GetBoolean();
            Render();
        }
        ended=true;
        Render();
    }

    internal void Snapshot(string path)
    {
        mode="manual";camera="live";mouth=true;
        Options.Visibility=Visibility.Visible;
        Render();
        Layout.Measure(new Size(900,400));
        Layout.Arrange(new Rect(Layout.DesiredSize));
        Layout.UpdateLayout();
        var bitmap=new System.Windows.Media.Imaging.RenderTargetBitmap((int)Layout.DesiredSize.Width+1,(int)Layout.DesiredSize.Height+1,96,96,PixelFormats.Pbgra32);
        bitmap.Render(Layout);
        var encoder=new System.Windows.Media.Imaging.PngBitmapEncoder();
        encoder.Frames.Add(System.Windows.Media.Imaging.BitmapFrame.Create(bitmap));
        using var output=File.Create(path);
        encoder.Save(output);
    }

    private void Notify(DockState state)
    {
        timer.Stop();
        notice=string.IsNullOrEmpty(state.Text)||state.Text=="Paused"?null:state;
        if(notice is {Mood:not Mood.Listening})timer.Start();
        Render();
    }

    private void Render()
    {
        bool paused=mode=="paused";
        void Mark(Button button,bool on) {
            button.Background=Brush(on?"#174740":"#292F3D");
            button.Foreground=Brush(on?"#85F6D6":"#C0C9D9");
        }
        foreach(var b in new[]{Camera,Mouth,Voice,Pause,Slower,Faster,Local,Flash,Scribe})
            b.IsEnabled=!ended && mode!="starting";
        Mouth.IsEnabled &= source=="head" && camera!="off";
        Faster.IsEnabled &= source=="head" && speed<3;
        Slower.IsEnabled &= source=="head" && speed>.5;
        CamText.Text=source=="head"?"Head":"Gaze";
        Mark(Camera,camera!="off"); Mark(Mouth,mouth && camera!="off"); Mark(Voice,voice!="off");
        Mark(Local,tier=="local");Mark(Flash,tier=="flash");Mark(Scribe,tier=="scribe");
        Speed.Text=$"{speed:0.0#}×";
        Pause.Background=Brush(paused?"#FFCF8F":"#68E5C5"); Pause.Foreground=Brush("#112027");
        ActionText.Text=paused?"Resume":"Pause";
        Playback.Text=paused?"\uE768":"\uE769";
        var text=ended?"Core stopped. Restart Nadhra.":mode=="starting"?"Starting Nadhra…":
            notice?.Text ?? (paused?"Paused  ·  F8 to resume":camera=="starting"?"Starting camera…":
            camera=="lost"?"Face the camera and hold still":voice=="starting"?"Starting microphone…":
            camera=="off" && voice=="off"?"Choose Head or Voice to start":
            (camera=="live"?"Tracking":"Voice only")+(voice=="live"?"  ·  "+(tier=="local"?"Local voice":"Tapra "+tier):"")+"  ·  F8 to pause");
        Dot.Fill=Brush(ended||paused||camera=="lost"||notice?.Mood==Mood.Trouble?"#FFCB75":"#68E5C5");
        Status.Text=text;
    }

    private static SolidColorBrush Brush(string hex)=>new((Color)ColorConverter.ConvertFromString(hex));
    private void Command(object sender,RoutedEventArgs e)
    {
        if(core is not {HasExited:false})return;
        try {core.StandardInput.WriteLine((string)((Button)sender).Tag);core.StandardInput.Flush();}
        catch(IOException){ended=true;Render();}
    }
    private void Settings(object sender,RoutedEventArgs e) =>
        Options.Visibility=Options.IsVisible?Visibility.Collapsed:Visibility.Visible;
    private void Exit(object sender,RoutedEventArgs e)=>Close();
    [DllImport("user32.dll",EntryPoint="GetWindowLongPtrW")] private static extern nint GetWindowLongPtr(nint h,int index);
    [DllImport("user32.dll",EntryPoint="SetWindowLongPtrW")] private static extern nint SetWindowLongPtr(nint h,int index,nint value);
}
