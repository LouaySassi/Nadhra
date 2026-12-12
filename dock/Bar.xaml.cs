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
    private readonly DispatcherTimer timer = new() { Interval = TimeSpan.FromSeconds(5) };
    private readonly SpeechCue feedback = new();
    private readonly PointerCue pointer = new();
    private string? transcript;
    private bool waiting;
    private bool closing;
    private bool faceWarning;
    private DateTime errorUntil;
    private string mode="starting", camera="off", voice="off", tier="local", source="head";
    private bool mouth;
    private double speed=1;
    private DockState? notice;
    private bool ended;

    public Bar()
    {
        InitializeComponent();
        SizeChanged += (_,_)=>feedback.Top=Top+ActualHeight-12;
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
            closing=true;
            timer.Stop();
            feedback.Close();
            pointer.Close();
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
            if(closing)return;
            if(DockState.From(line) is { } message) { Notify(message); continue; }
            using var doc=JsonDocument.Parse(line);
            var e=doc.RootElement;
            switch(e.GetProperty("type").GetString()){
                case "heard": transcript=e.GetProperty("text").GetString()??""; continue;
                case "audio_level": feedback.Level(e.GetProperty("level").GetDouble());continue;
                case "processing":
                    waiting=true;
                    feedback.Present("Understanding speech…","","process");
                    continue;
                case "hold": pointer.Draw(e.GetProperty("progress").GetDouble());continue;
                case "ripple": pointer.Draw(1,true,e.GetProperty("x").GetDouble(),e.GetProperty("y").GetDouble());continue;
                case "controls":break;
                default:continue;
            }
            string Field(string key)=>e.GetProperty(key).GetString()!;
            var oldCamera=camera;
            var oldVoice=voice;
            mode=Field("mode");camera=Field("camera");voice=Field("voice");tier=Field("tier");source=Field("source");
            speed=e.GetProperty("speed").GetDouble();mouth=e.GetProperty("mouth").GetBoolean();
            if(camera!="live"||!mouth||mode!="manual")pointer.Clear();
            if(camera!="lost" && faceWarning){
                feedback.Dismiss();
                faceWarning=false;
            }
            if(camera=="lost" && oldCamera=="live" && !waiting && mode=="manual" && DateTime.UtcNow>=errorUntil){
                faceWarning=true;
                feedback.Present("Face lost","Face the camera to continue","warn");
            }
            if(voice=="off" && oldVoice!="off" && waiting){
                waiting=false;transcript=null;feedback.Dismiss();
            }
            Render();
        }
        if(closing)return;
        ended=true;
        pointer.Clear();
        feedback.Present("Core stopped","Restart Nadhra","error");
        Render();
    }

    internal void Snapshot(string path,string? example=null)
    {
        mode="manual";camera="live";mouth=true;
        if(example==null)Options.Visibility=Visibility.Visible;
        else{
            voice="live";
            bool error=example=="error";
            feedback.Present(error?"Command not recognized · Try again":"Opening YouTube",error?"اهبط للصفحة هذي":"حل اليوتيوب",error?"error":"done",true);
            var sample=(FrameworkElement)feedback.Content;
            feedback.Content=null;
            Layout.Children.Add(sample);
        }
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
        if(closing)return;
        timer.Stop();
        var text=state.Text;
        faceWarning=false;
        if(state.Mood==Mood.Trouble)errorUntil=DateTime.UtcNow.AddSeconds(7);
        if(text=="Listening…"){
            waiting=true;transcript=null;pointer.Clear();
            feedback.Present("Listening","","listen");
        }else if(state.Mood==Mood.Listening){
            waiting=false;
            feedback.Present(text,transcript!=null && !text.Contains(transcript)?transcript:"","agent");
        }else if(transcript!=null||state.Mood==Mood.Trouble||waiting||mode is "auto" or "confirm"){
            waiting=false;
            if(text.Length==0)feedback.Dismiss();
            else feedback.Present(text,transcript??"",state.Mood==Mood.Trouble?"error":state.Mood==Mood.Idle?"warn":"done");
        }
        transcript=null;
        notice=string.IsNullOrEmpty(state.Text)||state.Text=="Paused"?null:state;
        timer.Interval=TimeSpan.FromSeconds(state.Mood==Mood.Trouble?7:5);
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
        Dot.Fill=Brush(ended||notice?.Mood==Mood.Trouble?"#FF909A":paused||camera=="lost"||camera=="starting"||voice=="starting"?"#FFCB75":mode=="auto"?"#CEB5FF":"#68E5C5");
        Status.Text=ended?text:paused?"Paused  ·  F8 or hold at top center to resume":
            camera=="lost"?"Face the camera and hold still":
            mode=="auto"?"Assistant working  ·  Pause to stop":
            mode=="confirm"?"Say select to start or back to cancel":
            waiting?"Voice active":notice is {Mood:Mood.Trouble}? "Action not completed":
            camera=="live" && notice!=null?"Tracking  ·  F8 to pause":text;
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
