using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Media.Animation;
using System.Windows.Media.Effects;
using System.Windows.Shapes;
using System.Windows.Threading;

namespace Nadhra.Dock;

// Neither feedback window participates in hit testing or takes foreground focus.
internal class PassiveWindow : Window
{
    protected static bool Motion => SystemParameters.ClientAreaAnimation;
    protected static SolidColorBrush Ink(string hex) => new((Color)ColorConverter.ConvertFromString(hex));
    protected PassiveWindow()
    {
        WindowStyle=WindowStyle.None;
        AllowsTransparency=true;
        Background=Brushes.Transparent;
        ResizeMode=ResizeMode.NoResize;
        ShowActivated=false;
        FontFamily=Program.Font;
        ShowInTaskbar=false;
        Topmost=true;
        IsHitTestVisible=false;
        SourceInitialized+=(_,_)=>{
            var h=new WindowInteropHelper(this).Handle;
            SetWindowLongPtr(h,-20,GetWindowLongPtr(h,-20)|0x20|0x80|0x08000000);
        };
    }

    [DllImport("user32.dll",EntryPoint="GetWindowLongPtrW")] static extern nint GetWindowLongPtr(nint h,int index);
    [DllImport("user32.dll",EntryPoint="SetWindowLongPtrW")] static extern nint SetWindowLongPtr(nint h,int index,nint value);
}

internal sealed class PointerCue : PassiveWindow
{
    private readonly System.Windows.Shapes.Path arc=new(){Stroke=Ink("#67FFE0"),StrokeThickness=5,
        StrokeStartLineCap=PenLineCap.Round,StrokeEndLineCap=PenLineCap.Round};
    private readonly Ellipse ring=new(){Stroke=Ink("#49F8A8"),StrokeThickness=4};
    private readonly DispatcherTimer timer=new();
    private bool clicked;

    public PointerCue()
    {
        Width=Height=88;
        var grid=new Grid();
        grid.Children.Add(new Ellipse{Width=46,Height=46,Stroke=Ink("#AA101725"),StrokeThickness=7});
        grid.Children.Add(arc);
        grid.Children.Add(ring);
        Content=grid;
        timer.Tick+=(_,_)=>Clear();
    }

    public void Clear()
    {
        timer.Stop();
        clicked=false;
        Hide();
    }

    public void Draw(double progress, bool click=false, double x=0, double y=0)
    {
        if(!click && clicked) return;
        if(!click && progress<=0){ Clear();return; }
        if(!click){
            if(!GetCursorPos(out var p)){ Clear();return; }
            x=p.X;y=p.Y;
        }
        var dpi=VisualTreeHelper.GetDpi(this);
        Left=x/dpi.DpiScaleX-44;
        Top=y/dpi.DpiScaleY-44;
        clicked=click;
        timer.Stop();
        timer.Interval=TimeSpan.FromMilliseconds(click?380:220);
        timer.Start();
        arc.Visibility=click?Visibility.Hidden:Visibility.Visible;
        ring.Visibility=click?Visibility.Visible:Visibility.Hidden;
        if(click){
            ring.Width=ring.Height=56;
            var scale=new ScaleTransform();
            ring.RenderTransformOrigin=new Point(.5,.5);
            ring.RenderTransform=scale;
            if(Motion){
                var ease=new DoubleAnimation(.55,1.45,TimeSpan.FromMilliseconds(360));
                scale.BeginAnimation(ScaleTransform.ScaleXProperty,ease);
                scale.BeginAnimation(ScaleTransform.ScaleYProperty,ease);
                ring.BeginAnimation(OpacityProperty,new DoubleAnimation(1,0,TimeSpan.FromMilliseconds(370)){FillBehavior=FillBehavior.Stop});
            }
        } else {
            var a=Math.Clamp(progress,.005,.999)*2*Math.PI;
            var path=new StreamGeometry();
            using(var g=path.Open()){
                g.BeginFigure(new Point(44,21),false,false);
                g.ArcTo(new Point(44+23*Math.Sin(a),44-23*Math.Cos(a)),new Size(23,23),0,a>Math.PI,SweepDirection.Clockwise,true,false);
            }
            arc.Data=path;
        }
        if(!IsVisible)Show();
    }

    [StructLayout(LayoutKind.Sequential)] private struct Pixel { public int X,Y; }
    [DllImport("user32.dll")] private static extern bool GetCursorPos(out Pixel point);
}

internal sealed class SpeechCue : PassiveWindow
{
    private readonly Border card=new(){CornerRadius=new(17),BorderThickness=new(1.5),
        Padding=new(22,13,22,15),Margin=new(12),HorizontalAlignment=HorizontalAlignment.Center,
        MinWidth=300,MaxWidth=610};
    private readonly TextBlock heard=new(){FontSize=21,FontWeight=FontWeights.SemiBold,
        Foreground=Brushes.White,TextWrapping=TextWrapping.Wrap,TextAlignment=TextAlignment.Center,MaxHeight=120,Margin=new(0,6,0,0)};
    private readonly TextBlock result=new(){FontSize=16,FontWeight=FontWeights.SemiBold,TextWrapping=TextWrapping.Wrap,
        TextAlignment=TextAlignment.Center,MaxWidth=490};
    private readonly Path icon=new(){Width=24,Height=24,StrokeThickness=1.8,StrokeStartLineCap=PenLineCap.Round,
        StrokeEndLineCap=PenLineCap.Round,StrokeLineJoin=PenLineJoin.Round,LayoutTransform=new ScaleTransform(.85,.85),Margin=new(0,0,9,0)};
    private readonly StackPanel wave=new(){Orientation=Orientation.Horizontal,Height=30,
        HorizontalAlignment=HorizontalAlignment.Center,Margin=new(0,6,0,0)};
    private readonly TranslateTransform shift=new();
    private readonly DispatcherTimer expiry=new();
    private readonly double[] history=new double[25];
    private readonly DropShadowEffect glow=new(){ShadowDepth=0,BlurRadius=16};
    private string previous="";
    private long previousUntil;
    public bool Listening { get; private set; }

    public SpeechCue()
    {
        Width=Math.Min(650,SystemParameters.WorkArea.Width);
        SizeToContent=SizeToContent.Height;
        Left=SystemParameters.WorkArea.Left+(SystemParameters.WorkArea.Width-Width)/2;
        var stack=new StackPanel();
        var headline=new StackPanel{Orientation=Orientation.Horizontal,HorizontalAlignment=HorizontalAlignment.Center};
        headline.Children.Add(icon);
        headline.Children.Add(result);
        stack.Children.Add(headline);
        stack.Children.Add(heard);
        stack.Children.Add(wave);
        for(int i=0;i<history.Length;i++)
            wave.Children.Add(new Border{Width=5,Height=4,Background=Ink("#70EBD5"),Margin=new(2,0,2,0),CornerRadius=new(3)});
        card.Child=stack;
        card.RenderTransform=shift;
        card.Effect=glow;
        Content=card;
        expiry.Tick+=(_,_)=>Dismiss();
    }

    public void Dismiss(){expiry.Stop();Listening=false;Hide();}

    public void Level(double level)
    {
        if(!Listening)return;
        Array.Copy(history,1,history,0,history.Length-1);
        history[^1]=Math.Clamp(level,0,1);
        for(int i=0;i<history.Length;i++)
            ((Border)wave.Children[i]).Height=4+26*history[i];
    }

    public void Present(string action,string transcript,string style,bool renderOnly=false)
    {
        expiry.Stop();
        Listening=style=="listen";
        bool error=style=="error", busy=style is "agent" or "process";
        string color=style switch{
            "error"=>"#FF909A","agent"=>"#D4B5FF","warn"=>"#FFD298",
            "listen" or "process"=>"#86DBFF",_=>"#78F0C3"};
        var accent=Ink(color);
        card.Background=Ink(error?"#FF391B29":style=="agent"?"#FF291F42":"#FF151F30");
        card.BorderBrush=result.Foreground=icon.Stroke=accent;
        glow.Color=accent.Color;
        glow.Opacity=.27;
        icon.Data=style switch{"error" or "warn"=>Icons.Alert,"done"=>Icons.Done,"agent"=>Icons.Agent,"process"=>Icons.Busy,_=>Icons.Voice};
        result.Text=action;
        // A second speech burst must not immediately erase the last result.
        if(style is "listen" or "process"){
            if(Environment.TickCount64<previousUntil)transcript="Last · "+previous;
        }else if(style is "done" or "error" or "warn"){
            previous=transcript.Length==0?action:$"{action}  ·  {transcript}";
            previousUntil=Environment.TickCount64+7000;
        }
        heard.FontSize=style is "listen" or "process"?15:21;
        heard.Text=transcript;
        heard.FlowDirection=transcript.Any(c=>c>='\u0600' && c<='\u06ff')?FlowDirection.RightToLeft:FlowDirection.LeftToRight;
        heard.Visibility=transcript.Length==0?Visibility.Collapsed:Visibility.Visible;
        wave.Visibility=Listening?Visibility.Visible:Visibility.Collapsed;
        if(Listening){Array.Clear(history);Level(0);}
        shift.BeginAnimation(TranslateTransform.XProperty,null);
        glow.BeginAnimation(DropShadowEffect.OpacityProperty,null);
        if(renderOnly)return;
        if(!IsVisible)Show();
        if(Motion && error){
            var shake=new DoubleAnimationUsingKeyFrames();
            int t=0;
            foreach(double x in new[]{0,-8,7,-5,4,-2,0}){
                shake.KeyFrames.Add(new LinearDoubleKeyFrame(x,KeyTime.FromTimeSpan(TimeSpan.FromMilliseconds(t))));
                t+=50;
            }
            shift.BeginAnimation(TranslateTransform.XProperty,shake);
        } else if(Motion && (busy||Listening)){
            glow.BeginAnimation(DropShadowEffect.OpacityProperty,new DoubleAnimation(.18,.62,TimeSpan.FromMilliseconds(740)){
                AutoReverse=true,RepeatBehavior=RepeatBehavior.Forever});
        }
        if(!Listening && !busy){
            expiry.Interval=TimeSpan.FromSeconds(7);
            expiry.Start();
        }
    }
}
