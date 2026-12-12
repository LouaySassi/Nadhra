using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Media;
using System.Windows.Threading;

namespace Nadhra.Dock;

internal enum Expression { Idle, Sleep, Gaze, Listen, Think, Confirm, Happy, Error }

// Native rendering of Nadhra Iris v3, in the supplied SVG's coordinate system.
public sealed class Iris : FrameworkElement
{
    static readonly Brush Skin = MakeSkin();
    static readonly Brush Ink = new SolidColorBrush(Color.FromRgb(23,43,43));
    static readonly Brush Mint = new SolidColorBrush(Color.FromRgb(105,230,200));
    static readonly Geometry Corners = Geometry.Parse("M108 92V72H128 M272 72H292V92 M108 208V228H128 M272 228H292V208");
    static readonly Geometry Smile = Geometry.Parse("M165 155 Q176 134 187 155 M213 155 Q224 134 235 155");
    static readonly Geometry Star = Geometry.Parse("M0 -19 Q2 -2 17 0 Q2 2 0 19 Q-2 2 -17 0 Q-2 -2 0 -19Z");
    static readonly Geometry Z = Geometry.Parse("M265 101H285L265 122H285 M289 75H304L289 90H304");
    static readonly Pen Accent = Round(Mint,6);
    static readonly Pen Eyes = Round(Ink,9);
    static readonly Pen Orbit = new(Mint,5) { DashStyle = new DashStyle([2,4],0) };
    static readonly Rect Body = new(128,78,144,144);
    static Pen Round(Brush brush,double width) => new(brush,width) {
        StartLineCap=PenLineCap.Round, EndLineCap=PenLineCap.Round, LineJoin=PenLineJoin.Round
    };
    static Brush MakeSkin()
    {
        var b=new RadialGradientBrush { Center=new(.27,.18), GradientOrigin=new(.27,.18), RadiusX=.94, RadiusY=.94 };
        foreach(var (hex,at) in new[]{("#bbf0e5",0d),("#8cddd2",.43),("#66cbbd",.73),("#349d93",1d)})
            b.GradientStops.Add(new((Color)ColorConverter.ConvertFromString(hex),at));
        b.Freeze();
        return b;
    }

    [DllImport("user32.dll")] static extern bool GetCursorPos(out System.Drawing.Point pt);
    [DllImport("user32.dll")] static extern int GetSystemMetrics(int index);
    readonly DispatcherTimer timer = new(DispatcherPriority.Background);
    readonly Stopwatch clock = Stopwatch.StartNew();
    Expression state;
    double x,y,level,volume;
    public Iris()
    {
        timer.Interval=TimeSpan.FromMilliseconds(33);
        timer.Tick+=(_,_)=> {
            if(state==Expression.Gaze && GetCursorPos(out var p)){
                x+=.24*(Math.Clamp(2d*p.X/Math.Max(1,GetSystemMetrics(0))-1,-1,1)-x);
                y+=.24*(Math.Clamp(2d*p.Y/Math.Max(1,GetSystemMetrics(1))-1,-1,1)-y);
            }
            volume+=.22*(level-volume);
            level*=.92;
            InvalidateVisual();
        };
        IsVisibleChanged+=(_,_)=>UpdateTimer();
        Loaded+=(_,_)=>UpdateTimer();
        Unloaded+=(_,_)=>timer.Stop();
        MouseEnter+=(_,_)=>InvalidateVisual();
        MouseLeave+=(_,_)=>InvalidateVisual();
    }

    void UpdateTimer() => timer.IsEnabled=IsLoaded && IsVisible && SystemParameters.ClientAreaAnimation;
    internal void Level(double value) => level=Math.Clamp(value,0,1);
    internal void Show(Expression next)
    {
        if(state==next)return;
        state=next;
        clock.Restart();
        level=volume=x=y=0;
        UpdateTimer();
        InvalidateVisual();
    }

    protected override void OnRender(DrawingContext dc)
    {
        dc.DrawRectangle(Brushes.Transparent,null,new Rect(RenderSize));
        double scale=Math.Min(ActualWidth/244,ActualHeight/204);
        dc.PushTransform(new MatrixTransform(scale,0,0,scale,ActualWidth/2-200*scale,ActualHeight/2-150*scale));
        bool wink=IsMouseOver && state is Expression.Gaze or Expression.Idle;
        Draw(dc,state,timer.IsEnabled?clock.Elapsed.TotalSeconds:0,x,y,volume,wink);
        dc.Pop();
    }

    internal static void Draw(DrawingContext d, Expression pose,double t,double x=0,double y=0,double volume=0,bool wink=false)
    {
        double wave=Math.Sin(t*Math.PI/2), tilt=0, lift=-4*wave, dx=0,dy=0;
        double h=t%6 is >5.84 and <5.97 ? 4 : 28;
        switch(pose){
            case Expression.Sleep:
                lift=5+4*Math.Sin(t*1.31);
                d.DrawGeometry(null,Accent,Z);
                break;
            case Expression.Gaze:
                d.DrawGeometry(null,Accent,Corners);
                dx=19*x; dy=15*y; tilt=6*x; lift=0;
                break;
            case Expression.Listen:
                foreach(int side in new[]{-1,1})
                    for(int i=0;i<3;i++){
                        double height=10+(16+70*volume)*(i==1?1:.56)*(.85+.15*Math.Cos(17*t+i));
                        d.DrawRoundedRectangle(Mint,null,new(196+side*(85+i*14),150-height/2,8,height),4,4);
                    }
                break;
            case Expression.Think:
                tilt=-8; dx=9; dy=-11; h*=.6;
                d.PushTransform(new RotateTransform(360*t/3.8,200,150));
                d.DrawEllipse(null,Orbit,new(200,150),100,95);
                d.DrawEllipse(Mint,null,new(300,150),10,10);
                d.Pop();
                break;
            case Expression.Confirm:
                double r=91+5*Math.Sin(t*4);
                d.PushOpacity(.65+.25*Math.Sin(t*4));
                d.DrawEllipse(null,Accent,new(200,150),r,r);
                d.Pop();
                break;
            case Expression.Happy:
                lift=-22*Math.Sin(Math.PI*Math.Min(1,t/.85)); tilt=-5;
                foreach(var pt in new Point[]{new(105,114),new(293,76)}){
                    d.PushTransform(new TranslateTransform(pt.X,pt.Y+5*wave));
                    d.DrawGeometry(Mint,null,Star);
                    d.Pop();
                }
                break;
            case Expression.Error:
                tilt=-7-2*wave; dx=5; dy=-4;
                break;
        }
        d.PushTransform(new TranslateTransform(0,lift));
        d.PushTransform(new RotateTransform(tilt,200,150));
        d.DrawRoundedRectangle(Skin,null,Body,57,57);
        if(pose==Expression.Happy)d.DrawGeometry(null,Eyes,Smile);
        else foreach(int center in new[]{176,224}){
            double height=wink && center==176?5:pose==Expression.Error && center==224?h*.48:h;
            Rect eye=pose==Expression.Sleep?new(center-10,153,20,7):new(center+dx-5,151+dy-height/2,10,height);
            d.DrawRoundedRectangle(Ink,null,eye,5,5);
        }
        d.Pop();
        d.Pop();
    }
}
