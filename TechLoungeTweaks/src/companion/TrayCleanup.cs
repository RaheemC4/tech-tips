using System;
using System.Collections.Generic;
using System.Drawing;
using System.Windows.Forms;
using Data=System.Collections.Generic.Dictionary<string,object>;

namespace TechLounge {
sealed partial class Popup {
    object cleanupResult;
    readonly HashSet<string> cleanupSelected=new HashSet<string>();
    bool expanded,review;
    int reviewStarted;
    static long Bytes(Data item){
        long n;
        return item.ContainsKey("bytes")&&long.TryParse(Convert.ToString(item["bytes"]),out n)?Math.Max(0,n):-1;
    }
    static string SizeText(long bytes){
        double n=bytes;int i=0;
        string[] units={"B","KB","MB","GB","TB"};
        while(n>=1024&&i<units.Length-1){n/=1024;i++;}
        return n.ToString(i<2?"0":i==2?"0.#":"0.##")+" "+units[i];
    }
    void RememberScan(Job job){
        if(Object.ReferenceEquals(cleanupResult,job.Result))return;
        cleanupResult=job.Result;cleanupSelected.Clear();expanded=false;review=false;
        foreach(Data row in Rows(job,"items"))
            if(Bytes(row)!=0&&Convert.ToBoolean(row["default"]))cleanupSelected.Add(Convert.ToString(row["id"]));
    }
    int CleanupHeight(Job job){
        RememberScan(job);
        int visible=0,empty=0;
        foreach(Data row in Rows(job,"items")){if(Bytes(row)==0)empty++;else visible++;}
        return (visible+(expanded?empty:0))*28+(empty>0?35:0);
    }
    long SelectionSize(Job job,out long total){
        total=0;long selected=0;
        foreach(Data row in Rows(job,"items")){
            long bytes=Math.Max(0,Bytes(row));
            total+=bytes;
            if(cleanupSelected.Contains(Convert.ToString(row["id"])))selected+=bytes;
        }
        return selected;
    }
    string CleanupAvailable(Job job){
        if(job.Result.ContainsKey("estimate"))return Convert.ToString(job.Result["estimate"]);
        long total;SelectionSize(job,out total);
        return SizeText(total);
    }
    void UpdateCleanupSelection(){
        Job job;
        if(page!="scan"||!tray.Jobs.TryGetValue("scan",out job)||!Has(job,"items"))return;
        long total;long selected=SelectionSize(job,out total);
        var amount=SizeText(selected).Split(' ');
        int percent=total==0?0:(int)Math.Round(100.0*selected/total);
        header.Describe("Disk cleanup",amount[0],amount[1],"of "+SizeText(total)+" selected","",percent);
        if(review)Primary("Delete "+SizeText(selected),CleanSelected);
        else if(total==0&&cleanupSelected.Count==0)Primary("Scan again",RefreshPage,"refresh");
        else Primary(selected>0?"Clean up "+SizeText(selected):"Clean selected",
            ReviewSelection,"spark",cleanupSelected.Count>0&&!job.Running);
    }
    void ReviewSelection(){
        reviewStarted=Environment.TickCount;
        review=true;Render();secondaryFooter.Focus();
    }
    void CleanSelected(){
        // Both pages use the same action area. A double-click must never confirm deletion.
        if(unchecked((uint)(Environment.TickCount-reviewStarted))<SystemInformation.DoubleClickTime)return;
        Job job;
        if(!review||page!="scan"||cleanupSelected.Count==0||!tray.Jobs.TryGetValue("scan",out job)||
            !Object.ReferenceEquals(job.Result,cleanupResult)||job.Running||tray.Updating)return;
        review=false;
        string[] ids=new List<string>(cleanupSelected).ToArray();
        page="clean";tray.Jobs.Remove("scan");tray.Run("clean",ids,true);
    }
    void ShowCleanupRows(Job job){
        RememberScan(job);
        if(review){
            bool bin=cleanupSelected.Contains("recycle");
            AddSymbol("notice",0,27,28,Color.FromArgb(255,190,86));
            Label("Delete selected files?",40,24,BodyWidth-40,32,13,true,body);
            var names=new List<string>();
            foreach(Data item in Rows(job,"items"))
                if(cleanupSelected.Contains(Convert.ToString(item["id"])))names.Add(Convert.ToString(item["name"]));
            var list=Label(String.Join(", ",names),0,64,BodyWidth,Math.Max(28,BodyHeight-120),10,false,body);
            list.AutoEllipsis=true;list.ForeColor=muted;
            var warning=Label(bin?"This permanently deletes the selected files and empties the Recycle Bin.":"The selected files will be permanently deleted.",
                0,BodyHeight-52,BodyWidth,50,10,true,body);
            warning.ForeColor=Color.FromArgb(255,193,136);
            UpdateCleanupSelection();return;
        }
        int empty=0,visible=0;
        foreach(Data item in Rows(job,"items")){if(Bytes(item)==0)empty++;else visible++;}
        if(expanded)visible+=empty;
        int rowHeight=Math.Min(41,(BodyHeight-(empty>0?34:0))/Math.Max(1,visible));
        int y=0;
        foreach(Data item in Rows(job,"items")){
            bool zero=Bytes(item)==0;
            if(!expanded&&zero)continue;
            string id=Convert.ToString(item["id"]);
            string name=id=="user_temp"?"Temporary files":id=="crash_dumps"?"Crash reports":Convert.ToString(item["name"]);
            var check=new TrayCheckBox{
                Tint=tray.Accent,Font=FontAt(10,true),Text=name+" · "+item["human"],
                Checked=cleanupSelected.Contains(id),Enabled=!zero,Tag=id,
                BackColor=BackColor,ForeColor=zero?muted:ForeColor
            };
            check.SetBounds(0,Pixels(y),Pixels(BodyWidth),Pixels(y+rowHeight)-Pixels(y));
            check.CheckedChanged+=(s,e)=>{
                if(check.Checked)cleanupSelected.Add(id);else cleanupSelected.Remove(id);
                UpdateCleanupSelection();
            };
            body.Controls.Add(check);y+=rowHeight;
        }
        if(visible==0){
            Label("No files to clean up",0,42,BodyWidth,34,12,true,body);
            Label("Scan again to check for new files.",0,78,BodyWidth,30,10,false,body).ForeColor=muted;
            y=115;
        }
        if(empty>0){
            var toggle=Button(expanded?"Hide empty categories":empty+(empty==1?" empty category":" empty categories"),
                0,y,BodyWidth,32,()=>{expanded=!expanded;Render();},body);
            toggle.Font=FontAt(9,true);toggle.ForeColor=muted;toggle.Disclosure=true;toggle.Expanded=expanded;
        }
        UpdateCleanupSelection();
    }
}
}
