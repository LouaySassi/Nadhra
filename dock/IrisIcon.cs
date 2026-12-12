using System.IO;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace Nadhra.Dock;

internal static class IrisIcon
{
    // One vector source for the live widget and every Windows icon size.
    public static void Export(string path)
    {
        int[] sizes=[16,24,32,48,64,128,256];
        using var writer=new BinaryWriter(File.Create(path));
        writer.Write((ushort)0);
        writer.Write((ushort)1);
        writer.Write((ushort)sizes.Length);
        int offset=6+16*sizes.Length;
        var frames=new List<byte[]>();
        foreach(int size in sizes){
            var visual=new DrawingVisual();
            using(var dc=visual.RenderOpen()){
                double scale=size/152d;
                dc.PushTransform(new MatrixTransform(scale,0,0,scale,size*.5-200*scale,size*.5-150*scale));
                Iris.Draw(dc,Expression.Idle,0);
                dc.Pop();
            }
            var image=new RenderTargetBitmap(size,size,96,96,PixelFormats.Pbgra32);
            image.Render(visual);
            var png=new PngBitmapEncoder();
            png.Frames.Add(BitmapFrame.Create(image));
            using var stream=new MemoryStream();
            png.Save(stream);
            var bytes=stream.ToArray();
            frames.Add(bytes);
            writer.Write((byte)size);
            writer.Write((byte)size);
            writer.Write((ushort)0);
            writer.Write((ushort)1);
            writer.Write((ushort)32);
            writer.Write(bytes.Length);
            writer.Write(offset);
            offset+=bytes.Length;
        }
        foreach(var frame in frames)writer.Write(frame);
    }
}
