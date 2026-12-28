using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Runtime.InteropServices;
using Microsoft.Win32;
namespace TechLounge {
// Use the slider mark even at notification-area sizes.
static class TrayGlyph {
    [DllImport("user32.dll")] static extern bool DestroyIcon(IntPtr handle);
    public static Icon Create(Color accent,bool active,bool light,bool issue=false) {
        using(var bitmap=new Bitmap(32,32)) {
            using(var g=Graphics.FromImage(bitmap)) {
                g.Clear(Color.Transparent);g.SmoothingMode=SmoothingMode.AntiAlias;
                using(var shape=Popup.Round(new Rectangle(0,0,31,31),8))
                using(var fill=new LinearGradientBrush(new Rectangle(0,0,32,32),active?accent:Color.FromArgb(102,213,255),active?accent:Color.FromArgb(34,71,249),60f))g.FillPath(fill,shape);
                using(var pen=new Pen(Color.White,2)){
                    pen.StartCap=pen.EndCap=LineCap.Round;
                    for(int i=0;i<3;i++){
                        int y=9+i*7;
                        g.DrawLine(pen,7,y,25,y);
                        g.FillEllipse(Brushes.White,(i==0?12:i==1?21:10)-3,y-3,6,6);
                    }
                }
                if(issue) {
                    g.FillEllipse(Brushes.MidnightBlue,19,0,13,13);
                    g.FillEllipse(Brushes.Orange,21,2,9,9);
                }
            }
            IntPtr handle=bitmap.GetHicon();
            try {using(var borrowed=Icon.FromHandle(handle))return (Icon)borrowed.Clone();}
            finally {DestroyIcon(handle);}
        }
    }
    public static bool LightTaskbar() {
        using(var key=Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"))
            return key!=null && Convert.ToInt32(key.GetValue("SystemUsesLightTheme",0))!=0;
    }
}
}
