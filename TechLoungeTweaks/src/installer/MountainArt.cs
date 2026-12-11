using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Reflection;

// Loaded only for a visible popup or setup. No image decoder or timer runs in the idle tray.
sealed class MountainArt : IDisposable {
    static Bitmap Load(string name) {
        using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream(name))
        using(var image=new Bitmap(stream)) return new Bitmap(image);
    }
    readonly Bitmap sky=Load("Alpine"),mark=Load("Mark");
    public void Paint(Graphics g,Rectangle panel,Rectangle logo,Color surface) {
        if(!g.IsVisible(panel))return;
        var previous=g.Save();
        g.InterpolationMode=InterpolationMode.HighQualityBicubic;
        g.SetClip(panel,CombineMode.Intersect);
        int height=Math.Max(panel.Height+2,(int)Math.Round(panel.Width*(double)sky.Height/sky.Width));
        g.DrawImage(sky,new Rectangle(panel.X-1,panel.Y-(height-panel.Height)*2/5,panel.Width+2,height));
        using(var tint=new LinearGradientBrush(panel,Color.FromArgb(145,6,9,20),Color.Transparent,0f))g.FillRectangle(tint,panel);
        var fade=new Rectangle(panel.X,panel.Y+panel.Height/2,panel.Width,panel.Height-panel.Height/2+1);
        using(var b=new LinearGradientBrush(Rectangle.Inflate(fade,2,2),Color.FromArgb(0,surface),surface,90f)){
            b.InterpolationColors=new ColorBlend{Positions=new float[]{0,.05f,.97f,1},Colors=new Color[]{Color.FromArgb(0,surface),Color.FromArgb(0,surface),surface,surface}};
            g.FillRectangle(b,fade);
        }
        g.DrawImage(mark,logo);
        g.Restore(previous);
    }
    public void Dispose(){sky.Dispose();mark.Dispose();}
}
