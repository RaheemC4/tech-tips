using System;
using System.Collections.Generic;
using System.Drawing;
using System.Windows.Forms;

namespace TechLounge {
// Only the result has a window. Explorer keeps focus throughout the cleanup.
sealed class TempNotice : Form {
    readonly Timer dismiss=new Timer{Interval=3000};
    const TextFormatFlags Format=TextFormatFlags.SingleLine|TextFormatFlags.VerticalCenter|
        TextFormatFlags.HorizontalCenter|TextFormatFlags.NoPrefix|TextFormatFlags.EndEllipsis;

    internal static string Message(Dictionary<string,object> reply) {
        object value;
        if(reply==null || reply.ContainsKey("error") || !reply.TryGetValue("files",out value))
            return "Couldn’t clear temporary files";
        long count=Convert.ToInt64(value);
        return count.ToString("N0")+(count==1?" temporary file cleared":" temporary files cleared");
    }

    internal static void Clear() {
        Dictionary<string,object> result=null;
        try{result=Tray.CallWorker("clear-temp",null,false).GetAwaiter().GetResult();}
        catch(Exception ex){Program.Save("LastError",ex.Message);}
        using(var notice=new TempNotice(Message(result)))Application.Run(notice);
    }

    internal TempNotice(string message) {
        float scale=PopupDpi.PointerScale();
        var area=Screen.FromPoint(Cursor.Position).WorkingArea;
        int margin=(int)Math.Round(16*scale);
        Text=AccessibleName=message;
        FormBorderStyle=FormBorderStyle.None;
        AutoScaleMode=AutoScaleMode.None;
        ShowInTaskbar=false;
        StartPosition=FormStartPosition.Manual;
        TopMost=true;
        DoubleBuffered=true;
        BackColor=Color.FromArgb(18,92,216);
        ForeColor=Color.White;
        Font=Popup.FontFor(10,true,scale);
        int width=Math.Min(area.Width-2*margin,TextRenderer.MeasureText(Text,Font).Width+2*margin);
        int height=(int)Math.Round(42*scale);
        Bounds=new Rectangle(area.Right-width-margin,area.Bottom-height-margin,width,height);
        using(var outline=Popup.Round(ClientRectangle,(int)Math.Round(12*scale)))Region=new Region(outline);
        PopupMotion.ReloadPreference();
        var motion=new PopupMotion(this,PopupMotion.Enabled());
        Shown+=(s,e)=>{motion.Show();dismiss.Start();};
        dismiss.Tick+=(s,e)=>{dismiss.Stop();Close();};
        Disposed+=(s,e)=>dismiss.Dispose();
    }

    protected override bool ShowWithoutActivation {get{return true;}}
    protected override CreateParams CreateParams {
        get {
            var cp=base.CreateParams;
            cp.ExStyle|=0x08000000|0x80|0x20; // NOACTIVATE, TOOLWINDOW, TRANSPARENT
            return cp;
        }
    }
    protected override void OnPaint(PaintEventArgs e){
        TextRenderer.DrawText(e.Graphics,Text,Font,ClientRectangle,ForeColor,Format);
    }
}
}
