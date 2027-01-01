using System;
using System.Drawing;
using System.Windows.Forms;

namespace TechLounge {
// Shown only from the desktop command, before Windows displays its own prompt.
sealed class MemoryApproval:Form {
    readonly MountainArt art=new MountainArt();
    readonly float scale;
    int P(int value){return (int)Math.Round(scale*value);}
    internal MemoryApproval(ReduceMemory.Action action,float dpi,Rectangle area){
        bool setup=action==ReduceMemory.Action.InstallAndTrim;
        if(!setup && action!=ReduceMemory.Action.Trim)throw new ArgumentOutOfRangeException("action");
        scale=Math.Min(dpi,Math.Min(area.Width/360f,area.Height/460f));
        Text="Reduce Memory · Tech Lounge Tweaks";
        AccessibleName=Text;
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        FormBorderStyle=FormBorderStyle.None;
        StartPosition=FormStartPosition.Manual;
        AutoScaleMode=AutoScaleMode.None;
        BackColor=TrayHeader.Surface;
        DoubleBuffered=true;
        int width=Math.Min(P(482),area.Width-P(24)),margin=P(24);
        int y=P(103);
        var muted=Color.FromArgb(200,212,233);
        AddLine("Windows needs admin approval to trim Desktop Window Manager’s memory. Your apps stay open.",
            width,margin,ref y,11,false,Color.White);
        y+=P(18);
        AddLine("Expected Windows prompt",width,margin,ref y,10,true,Color.FromArgb(143,193,255));
        y+=P(3);
        AddLine(setup?"Windows PowerShell":MemoryNative.FileName,width,margin,ref y,14,true,Color.White);
        y+=P(5);
        AddLine(setup?"Check that Microsoft is the publisher. PowerShell sets up the helper and any enabled memory checks."
                     :"This helper is unsigned, so Windows may show “Unknown publisher”. Tech Lounge checks the file against its bundled copy before launch.",
            width,margin,ref y,10,false,muted);
        y+=P(15);
        AddLine("If the name differs or you didn’t start this, choose No.",width,margin,ref y,10,false,muted);
        y+=P(20);
        PopupMotion.ReloadPreference();
        var accent=Tray.ThemeAccent();
        int half=(width-2*margin-P(10))/2;
        var cancel=new GlassButton{Text="Cancel",DialogResult=DialogResult.Cancel,Tint=accent,TabIndex=0,
            Font=TrayType.At(11,true,scale),Bounds=new Rectangle(margin,y,half,P(44))};
        var next=new GlassButton{Text="Continue",DialogResult=DialogResult.OK,Primary=true,Tint=accent,TabIndex=1,
            Font=TrayType.At(11,true,scale),Bounds=new Rectangle(width-margin-half,y,half,P(44))};
        Controls.Add(cancel);
        Controls.Add(next);
        CancelButton=cancel;
        AcceptButton=next;
        int height=next.Bottom+P(21);
        Bounds=new Rectangle(area.Left+(area.Width-width)/2,area.Top+(area.Height-height)/2,width,height);
        using(var outline=Popup.Round(ClientRectangle,P(18)))Region=new Region(outline);
    }
    void AddLine(string text,int width,int margin,ref int y,int size,bool bold,Color ink){
        var line=new Label{Text=text,UseMnemonic=false,ForeColor=ink,Font=TrayType.At(size,bold,scale),
            MaximumSize=new Size(width-2*margin,0),AutoSize=true,Location=new Point(margin,y)};
        AccessibleDescription=(AccessibleDescription+" "+text).Trim();
        Controls.Add(line);
        y+=line.PreferredHeight;
    }
    protected override void OnPaint(PaintEventArgs e){
        base.OnPaint(e);
        art.Paint(e.Graphics,new Rectangle(0,0,Width,P(103)),new Rectangle(P(24),P(18),P(30),P(30)),BackColor);
        const TextFormatFlags flags=TextFormatFlags.NoPadding|TextFormatFlags.NoPrefix;
        TextRenderer.DrawText(e.Graphics,"Tech Lounge Tweaks",TrayType.At(11,true,scale),
            new Point(P(63),P(23)),Color.White,flags);
        TextRenderer.DrawText(e.Graphics,"Reduce Memory",TrayType.At(20,true,scale),
            new Point(P(24),P(56)),Color.White,flags);
    }
    protected override void Dispose(bool disposing){if(disposing)art.Dispose();base.Dispose(disposing);}
}
}
