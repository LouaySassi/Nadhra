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

/// <summary>
/// AgentDock's collapsed top notch, display only: it hangs from the top of the screen and glows while listening.
/// Clicks pass through it and it never takes focus, so it cannot get in the way of the head pointer.
/// </summary>
public sealed class NotchWindow : Window
{
    private const double Shoulder = 14, IdleWidth = 230, ActiveWidth = 440;
    public static readonly TimeSpan ResultTime = TimeSpan.FromSeconds(2.5);

    private readonly Grid _root = new() { HorizontalAlignment = HorizontalAlignment.Center, VerticalAlignment = VerticalAlignment.Top, Width = IdleWidth, MinHeight = 46, Margin = new Thickness(0, 0, 0, 56) }; // room for the glow below
    private readonly Path _body = new() { Fill = new SolidColorBrush(Color.FromRgb(3, 3, 5)) };
    private readonly Path _glow = new() { StrokeThickness = 7, Effect = new BlurEffect { Radius = 18 }, Opacity = 0 };
    private readonly Path _aura = new() { StrokeThickness = 30, Effect = new BlurEffect { Radius = 60 }, Opacity = 0 };
    private readonly Path _rim = new() { StrokeThickness = 1.4, Stroke = new SolidColorBrush(Color.FromArgb(230, 255, 255, 255)), Opacity = 0 };
    private readonly TextBlock _text = new() { Foreground = Brushes.White, FontSize = 12, FontWeight = FontWeights.SemiBold, VerticalAlignment = VerticalAlignment.Center, TextTrimming = TextTrimming.CharacterEllipsis, Margin = new Thickness(Shoulder + 26, 4, Shoulder + 24, 8) };
    private readonly DispatcherTimer _settle = new() { Interval = ResultTime };

    public NotchWindow()
    {
        Title = "Nadhra";
        WindowStyle = WindowStyle.None; AllowsTransparency = true; Background = Brushes.Transparent;
        ShowInTaskbar = false; Topmost = true; ResizeMode = ResizeMode.NoResize; ShowActivated = false;
        Width = ActiveWidth + 80; Height = 46 + 56; Top = 0;
        Left = SystemParameters.WorkArea.Left + (SystemParameters.WorkArea.Width - Width) / 2;
        FontFamily = new FontFamily(new Uri("pack://application:,,,/Nadhra.Dock;component/"), "./Fonts/#Poppins, Segoe UI");
        // On a Canvas so the outline never feeds back into the notch's size.
        var layers = new Canvas();
        foreach (var layer in new[] { _aura, _glow, _body, _rim }) layers.Children.Add(layer);
        _root.Children.Add(layers); _root.Children.Add(_text);
        _root.SizeChanged += (_, _) => Reshape();
        Content = _root;
        _settle.Tick += (_, _) => Show(new("", Mood.Idle));
        SourceInitialized += (_, _) =>
        {
            var handle = new WindowInteropHelper(this).Handle;
            // TRANSPARENT | TOOLWINDOW | NOACTIVATE
            SetWindowLongPtr(handle, -20, GetWindowLongPtr(handle, -20) | 0x20 | 0x80 | 0x08000000);
        };
        Show(new DockState("Starting…", Mood.Idle));
    }

    public void Show(DockState state)
    {
        _settle.Stop();
        if (state is { Mood: Mood.Done } or { Mood: Mood.Trouble, Text: "Not recognized" }) _settle.Start();
        _text.Text = state.Text;
        Glow(state.Mood switch
        {
            Mood.Listening => Rainbow(),
            Mood.Done => new SolidColorBrush(Color.FromRgb(60, 215, 130)),
            Mood.Trouble => new SolidColorBrush(Color.FromRgb(255, 150, 40)),
            _ => null
        }, pulse: state.Mood == Mood.Listening && SystemParameters.ClientAreaAnimation);
        _root.BeginAnimation(WidthProperty, new DoubleAnimation(state.Text.Length == 0 ? IdleWidth : ActiveWidth, TimeSpan.FromMilliseconds(260)) { EasingFunction = new CubicEase { EasingMode = EasingMode.EaseOut } });
    }

    /// <summary>Flush with the screen top, concave shoulders, rounded bottom corners.</summary>
    private void Reshape()
    {
        double w = _root.ActualWidth, h = _root.ActualHeight, s = Shoulder, r = Math.Min(16, (h - s) / 1.2);
        if (w <= 2 * s || h <= s) return;
        var edge = FormattableString.Invariant($"M0,0 Q{s},0 {s},{s} L{s},{h - r} Q{s},{h} {s + r},{h} L{w - s - r},{h} Q{w - s},{h} {w - s},{h - r} L{w - s},{s} Q{w - s},0 {w},0");
        _body.Data = Geometry.Parse(edge + " Z");
        _glow.Data = _rim.Data = _aura.Data = Geometry.Parse(edge);
    }

    private void Glow(Brush? brush, bool pulse)
    {
        _glow.BeginAnimation(OpacityProperty, null); _aura.BeginAnimation(OpacityProperty, null);
        _glow.Stroke = _aura.Stroke = brush;
        _rim.Opacity = brush is null ? 0 : .9; _glow.Opacity = brush is null ? 0 : 1; _aura.Opacity = brush is null ? 0 : .5;
        if (!pulse) return;
        static DoubleAnimation Breathe(double from, double to, double seconds) => new(from, to, TimeSpan.FromSeconds(seconds)) { AutoReverse = true, RepeatBehavior = RepeatBehavior.Forever, EasingFunction = new SineEase() };
        _glow.BeginAnimation(OpacityProperty, Breathe(.55, 1, 1.1));
        _aura.BeginAnimation(OpacityProperty, Breathe(.25, .7, 1.6));
    }

    private static Brush Rainbow() => new LinearGradientBrush
    {
        StartPoint = new Point(0, 0), EndPoint = new Point(1, 0),
        GradientStops = { new(Color.FromRgb(90, 140, 255), 0), new(Color.FromRgb(80, 220, 200), .3), new(Color.FromRgb(255, 170, 80), .55), new(Color.FromRgb(240, 90, 170), .8), new(Color.FromRgb(150, 110, 255), 1) }
    };

    [DllImport("user32.dll", EntryPoint = "GetWindowLongPtrW")] private static extern nint GetWindowLongPtr(nint window, int index);
    [DllImport("user32.dll", EntryPoint = "SetWindowLongPtrW")] private static extern nint SetWindowLongPtr(nint window, int index, nint value);
}
