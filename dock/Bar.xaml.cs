using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Media.Animation;
using System.Windows.Threading;

namespace Nadhra.Dock;

public partial class Bar : Window
{
    private Process? core;
    private readonly DispatcherTimer timer = new() { Interval = TimeSpan.FromSeconds(5) };
    private readonly SpeechCue feedback = new();
    private readonly PointerCue pointer = new();
    private string? transcript;
    private bool waiting, processing, asking, holding;
    private long resumeAllowedAt;
    private bool closing;
    private bool faceWarning;
    private DateTime errorUntil;
    private string mode="starting", camera="off", voice="off", tier="scribe", source="head";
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
        if (SystemParameters.WorkArea.Width<450)
            Layout.LayoutTransform=new ScaleTransform(SystemParameters.WorkArea.Width/450,SystemParameters.WorkArea.Width/450);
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
                case "audio_level":
                    var level=e.GetProperty("level").GetDouble();
                    MicScale.ScaleX=Math.Clamp(level,0,1);
                    feedback.Level(level);
                    Mascot.Level(level);
                    continue;
                case "processing":
                    MicScale.ScaleX=0;
                    waiting=processing=true;
                    Render();
                    feedback.Present(tier=="local"?"Recognizing locally…":$"Transcribing with Tapra {tier}…","","process");
                    continue;
                case "hold":
                    double progress=e.GetProperty("progress").GetDouble();
                    pointer.Draw(progress);
                    if(holding!=(progress>0)){
                        holding=progress>0;
                        RenderPhase();
                    }
                    continue;
                case "ripple": pointer.Draw(1,true,e.GetProperty("x").GetDouble(),e.GetProperty("y").GetDouble());continue;
                case "controls":break;
                default:continue;
            }
            string Field(string key)=>e.GetProperty(key).GetString()!;
            var oldCamera=camera;
            var oldVoice=voice;
            if(mode!="paused" && Field("mode")=="paused")
                resumeAllowedAt=Environment.TickCount64+650;
            mode=Field("mode");camera=Field("camera");voice=Field("voice");tier=Field("tier");source=Field("source");
            asking=e.TryGetProperty("asking",out var prompt) && prompt.GetBoolean();
            speed=e.GetProperty("speed").GetDouble();mouth=e.GetProperty("mouth").GetBoolean();
            if(camera!="live"||!mouth||mode!="manual"){holding=false;pointer.Clear();}
            if(camera!="lost" && faceWarning){
                feedback.Dismiss();
                faceWarning=false;
            }
            if(camera=="lost" && oldCamera=="live" && !waiting && mode=="manual" && DateTime.UtcNow>=errorUntil && !feedback.IsVisible){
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
        else if(example is "success" or "error"){
            voice="live";
            bool error=example=="error";
            feedback.Present(error?"Command not recognized · Try again":"Opening YouTube",error?"اهبط للصفحة هذي":"حل اليوتيوب",error?"error":"done",true);
            notice=new(error?"Command not recognized · Try again":"Opening YouTube",error?Mood.Trouble:Mood.Done);
            var sample=(FrameworkElement)feedback.Content;
            feedback.Content=null;
            Layout.Children.Add(sample);
        }
        switch(example){
            case "centering": camera="centering"; break;
            case "silent": voice="silent"; break;
            case "ready": voice="live"; MicScale.ScaleX=.45; break;
            case "lost": camera="lost"; break;
            case "hold": holding=true; break;
            case "processing": voice="live"; waiting=processing=true; break;
            case "sleep": mode="paused"; break;
            case "idle": camera="off"; mouth=false; break;
            case "confirm": mode="confirm"; break;
            case "think": mode="auto"; break;
            case "listen": voice="live"; waiting=true; MicScale.ScaleX=.8; break;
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
        processing=false;
        var text=state.Text;
        if(text=="Clicked")holding=false;
        faceWarning=false;
        if(state.Mood==Mood.Trouble)errorUntil=DateTime.UtcNow.AddSeconds(7);
        if(text=="Listening…"){
            waiting=true;holding=false;transcript=null;pointer.Clear();
            feedback.Present("Listening","","listen");
        }else if(state.Mood==Mood.Listening){
            waiting=false;
            feedback.Present(text,transcript!=null && !text.Contains(transcript)?transcript:"","agent");
        }else if(transcript!=null||state.Mood==Mood.Trouble||waiting||mode is "auto" or "confirm"){
            waiting=false;
            if(text.Length==0 && transcript!=null)feedback.Present("No action",transcript,"warn");
            else if(text.Length==0)feedback.Dismiss();
            else feedback.Present(text,transcript??"",state.Mood==Mood.Trouble?"error":state.Mood==Mood.Idle?"warn":"done");
        }
        transcript=null;
        notice=string.IsNullOrEmpty(state.Text)||state.Text=="Paused"?null:state;
        timer.Interval=TimeSpan.FromSeconds(text=="Hold again to resume"?3:state.Mood==Mood.Trouble?7:1.5);
        if(notice is {Mood:not Mood.Listening})timer.Start();
        Render();
    }

    private void Render()
    {
        bool paused=mode=="paused";
        RenderPhase();
        void Mark(Button button,bool on) {
            button.Background=Brush(on?"#2E68E5C5":"#14FFFFFF");
            button.Foreground=Brush(on?"#85F6D6":"#98A3B5");
        }
        foreach(var b in new[]{Camera,Mouth,Voice,Pause,Slower,Faster,Local,Flash,Scribe})
            b.IsEnabled=!ended && mode!="starting";
        Recenter.IsEnabled=!ended && source=="head" && camera is "live" or "lost" or "centering";
        Pause.Tag=paused?"resume":"pause";
        Mouth.IsEnabled &= source=="head" && camera!="off";
        Faster.IsEnabled &= source=="head" && speed<3;
        Slower.IsEnabled &= source=="head" && speed>.5;
        AutomationProperties.SetName(Camera,source=="head"?"Head":"Gaze");
        MicTrack.Visibility=voice=="live"?Visibility.Visible:Visibility.Hidden;
        if(voice!="live")MicScale.ScaleX=0;
        Mark(Camera,camera!="off"); Mark(Mouth,mouth && camera!="off"); Mark(Voice,voice!="off");
        if(voice=="silent"){
            Voice.Background=Brush("#502733");
            Voice.Foreground=Brush("#FFA6AE");
            Voice.ToolTip="No sound from Windows. Unmute your microphone or check Settings → System → Sound → Input.";
        }else Voice.ToolTip="Start or release the microphone";
        Mark(Local,tier=="local");Mark(Flash,tier=="flash");Mark(Scribe,tier=="scribe");
        Speed.Text=$"{speed:0.0#}×";
        Pause.Background=Brush(paused?"#FFCF8F":"#68E5C5"); Pause.Foreground=Brush("#112027");
        AutomationProperties.SetName(Pause,paused?"Resume":"Pause");
        Pause.Content=paused?Icons.Play:Icons.Pause;
    }

    // One phase drives both the expression and the visible label.
    private (Expression Pose,string Label,string Detail) CurrentPhase()
    {
        string service=tier=="local"?"Local voice":tier=="flash"?"Tapra Flash":"Tapra Scribe";
        if(ended)return (Expression.Error,"Stopped","Restart app");
        if(mode=="starting")return (Expression.Idle,"Starting","Getting ready");
        if(waiting)return processing
            ? (Expression.Think,"Processing",service)
            : (Expression.Listen,"Listening",service);
        if(notice?.Mood==Mood.Trouble)
            return notice.Text=="Cancelled" ? (Expression.Idle,"Cancelled","Task stopped")
                : (Expression.Error,mode=="paused"?"Paused":"Try again",
                    notice.Text.Split(" · ")[0] switch {
                        "Command not recognized" => "Unknown command",
                        "Try again" => "Action failed",
                        "Context changed or command expired" => "Command expired",
                        var reason => reason
                    });
        if(voice=="silent" && !asking && mode!="auto" && mode!="confirm")
            return (Expression.Error,mode=="paused"?"Paused":"No mic input","Check mic mute");
        if(mode=="paused")return (Expression.Sleep,"Paused",
            camera=="live" && mouth?(notice?.Text=="Hold again to resume"?"Hold again":"Top center ×2"):voice=="live"?"Say resume":"F8 to resume");
        if(mode=="confirm" || asking)return (Expression.Confirm,"Confirm",
            camera=="live" && mouth?"Hold mouth open":"Say select");
        if(mode=="auto")return (Expression.Think,"Working","Pause to stop");
        if(camera=="centering")return (Expression.Confirm,"Centering","Hold head still");
        if(camera=="starting")return (Expression.Idle,"Starting","Camera");
        if(voice=="starting")return (Expression.Idle,"Starting","Microphone");
        if(holding)return (Expression.Confirm,"Hold to click","Keep still");
        if(camera=="lost")return (Expression.Error,"Face lost","Face the camera");
        if(notice?.Mood==Mood.Done && notice.Text!="Ready"){
            if(notice.Text.StartsWith("Opening "))return (Expression.Happy,"Opening",notice.Text[8..]);
            return (Expression.Happy,notice.Text switch {
                "Clicked" or "Page up" or "Page down" or "Back" => notice.Text,
                _ => "Done"
            },camera=="live"?"Tracking":service);
        }
        if(camera=="live" && voice=="live")return (Expression.Gaze,"Voice ready","Tracking · "+(tier=="local"?"Local":"Tapra"));
        if(camera=="live")return (Expression.Gaze,"Tracking",source=="head"?"Head control":"Eye control");
        if(voice=="live")return (Expression.Idle,"Voice ready",service);
        return (Expression.Idle,"Ready","Start Head or Voice");
    }

    private void RenderPhase()
    {
        var (pose,label,detail)=CurrentPhase();
        Mascot.Show(pose);
        Status.Text=label;
        Hint.Text=detail;
        Phase.ToolTip=waiting?detail:notice?.Text ?? detail;
        var brush=Brush(pose switch {
            Expression.Error => "#FF939D",
            Expression.Sleep or Expression.Confirm => "#FFD193",
            Expression.Think => "#D6C1FF",
            _ => "#85F6D6"
        });
        Status.Foreground=brush;
        foreach(var stop in new[]{Glow,Halo}) {
            if(IsVisible && SystemParameters.ClientAreaAnimation)
                stop.BeginAnimation(GradientStop.ColorProperty,new ColorAnimation(brush.Color,TimeSpan.FromMilliseconds(350)));
            else stop.Color=brush.Color;
        }
    }

    private static SolidColorBrush Brush(string hex)=>new((Color)ColorConverter.ConvertFromString(hex));
    private void Command(object sender,RoutedEventArgs e)
    {
        if(core is not {HasExited:false})return;
        var command=(string)((Button)sender).Tag;
        if(command=="resume" && Environment.TickCount64<resumeAllowedAt)return;
        try {core.StandardInput.WriteLine(command);core.StandardInput.Flush();}
        catch(IOException){ended=true;Render();}
    }
    private void Settings(object sender,RoutedEventArgs e) =>
        Options.Visibility=Options.IsVisible?Visibility.Collapsed:Visibility.Visible;
    private void Exit(object sender,RoutedEventArgs e)=>Close();
    [DllImport("user32.dll",EntryPoint="GetWindowLongPtrW")] private static extern nint GetWindowLongPtr(nint h,int index);
    [DllImport("user32.dll",EntryPoint="SetWindowLongPtrW")] private static extern nint SetWindowLongPtr(nint h,int index,nint value);
}
