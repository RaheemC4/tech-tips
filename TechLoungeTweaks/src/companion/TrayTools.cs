using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Windows.Forms;
using Data=System.Collections.Generic.Dictionary<string,object>;

namespace TechLounge {
sealed partial class Popup {
    static bool Has(Job job,string key){return job!=null&&job.Result!=null&&job.Result.ContainsKey(key);}
    static IEnumerable<Data> Rows(Job job,string key){
        foreach(Data row in (System.Collections.IEnumerable)job.Result[key])yield return row;
    }
    static bool Failed(Job job){
        return job.Failed||Has(job,"error")||Has(job,"__error__")||(Has(job,"ok")&&!Convert.ToBoolean(job.Result["ok"]));
    }
    void AddSymbol(string symbol,int x,int y,int size,Color tint){var badge=new TraySymbolBadge(symbol,tint);badge.SetBounds(Pixels(x),Pixels(y),Pixels(size),Pixels(size));body.Controls.Add(badge);}

    void Detail(){
        Job job;tray.Jobs.TryGetValue(page,out job);displayedJob=job;
        if(page=="updates"){AppUpdates(job);return;}
        if(page=="servers"){SpeedServers();return;}
        if(page=="connection"){Connection();return;}
        if(page=="restore"&&job==null){Restore();return;}
        if(page=="scan"&&Has(job,"items")){ShowCleanupRows(job);return;}
        if(page=="drivers"&&Has(job,"gpus")){ShowDriverRows(job);return;}
        bool failed=job!=null&&Failed(job);
        bool running=job!=null&&job.Running;
        var title=page=="drivers"?"GPU drivers":page=="restore"?"Restore point":page=="power"?"Power plan":"Disk cleanup";
        var icon=page=="drivers"?"gpu":page=="restore"?"restore":page=="power"?"power":"clean";
        string status=failed?"Needs attention":job==null?"Ready":
            page=="drivers"?"Driver setup":page=="clean"?"Cleanup complete":"Complete";
        if(page=="restore"&&!failed)status=job.CreatedPoint?"Point created":"No new point";
        if(running)status=page=="drivers"?"Driver setup":page=="restore"?"Saving settings":
            page=="clean"?"Freeing space":"Finding files";
        header.Describe(title,status,"",running?"You can switch tools":page=="restore"?tray.RestorePoints.Caption:
            failed?"Check the details below":"",icon);
        if(running){
            detailMessage=Label("",0,BodyHeight/2-30,BodyWidth,28,10,true,body);
            detailMessage.TextAlign=ContentAlignment.MiddleCenter;
            loading=Activity(BodyHeight/2+8,TraySymbols.Colour(icon));UpdateLoading(job);
            Primary(page=="scan"?"Scanning…":page=="restore"?"Creating…":page=="clean"?"Cleaning…":"In progress",null,"",false);
            return;
        }
        var message=Label(job==null?"Ready.":job.Message??"Check the result in the app.",45,0,BodyWidth-45,30,10,true,body);
        FitMessage(message);message.Height=Math.Min(Pixels(BodyHeight-16),message.Height);
        message.Top=(Pixels(BodyHeight)-message.Height)/2;message.AutoEllipsis=true;
        bool notice=failed||(page=="restore"&&!job.CreatedPoint)||(page=="clean"&&Has(job,"notice"));
        AddSymbol(notice?"notice":"check",2,BodyHeight/2-16,32,
            notice?Color.FromArgb(255,190,61):TraySymbols.Colour("check"));
        if(page=="clean")Primary("Review cleanup",()=>{page="scan";tray.Run("scan",null,false);},"clean");
        else if(page=="drivers"||page=="scan")Primary("Check again",RefreshPage,"refresh");
        else if(page=="restore")Primary(job.CreatedPoint?"Create another":"Try again",()=>tray.Run("restore",null,true),"add");
    }
    void AppUpdates(Job job){
        string build=System.IO.Path.GetFileName(Program.Here);
        header.Describe("App updates","Tech Lounge","",tray.Preview?"Preview build":"Version "+build,"refresh");
        bool running=job!=null&&job.Running;
        bool queued=job!=null&&!running&&job.Completed==default(DateTime);
        bool current=job!=null&&job.Message==InstallerUpdates.CurrentStatus;
        string icon=current?"check":job!=null&&job.Failed?"notice":"refresh";
        string title=running?job.Message.TrimEnd('…'):queued?"Check queued":job==null?"Automatic updates":
            (job.Failed?"Last attempt":"Last check")+" · "+job.Completed.ToString("hh:mm tt",System.Globalization.CultureInfo.InvariantCulture);
        string summary=running?"You can switch tabs or close the tray.":job==null?"The first check will start shortly.":job.Message;
        int top=Math.Max(0,(BodyHeight-158)/2);
        AddSymbol(icon,5,top+10,23,icon=="notice"?Color.FromArgb(255,190,61):TraySymbols.Colour(icon));
        Label(title,44,top,BodyWidth-44,24,11,true,body);
        Label(summary,44,top+25,BodyWidth-44,49,10,false,body).ForeColor=muted;
        AddSymbol("download",5,top+95,23,TraySymbols.Colour("download"));
        Label("Background updates",44,top+84,BodyWidth-44,24,11,true,body);
        Label("Updates install quietly. Open windows keep working until you close them.",44,top+109,BodyWidth-44,49,10,false,body).ForeColor=muted;
        if(running)Activity(BodyHeight-7,Highlight).Report(job.Message);
        Primary(running?"In progress":queued?"Queued":"Check now",tray.CheckNow,"refresh",!running&&!queued);
    }
    void Restore(){
        header.Describe("Restore point","Before you tweak","",tray.RestorePoints.Caption,"restore");
        AddSymbol("restore",5,42,23,TraySymbols.Colour("restore"));
        Label("Windows settings",44,28,BodyWidth-44,25,11,true,body);
        Label("Save a copy before making changes.",44,54,BodyWidth-44,24,10,false,body).ForeColor=muted;
        AddSymbol("check",5,123,23,TraySymbols.Colour("check"));
        Label("Personal files",44,98,BodyWidth-44,25,11,true,body);
        Label("Your photos and documents stay as they are when you roll back.",44,124,BodyWidth-44,56,10,false,body).ForeColor=muted;
        Primary("Create point",()=>tray.Run("restore",null,true),"add");
    }
    void FitMessage(Label message){message.Height=Math.Max(Pixels(28),TextRenderer.MeasureText(message.Text,message.Font,new Size(message.Width,int.MaxValue),TextFormatFlags.WordBreak|TextFormatFlags.NoPrefix).Height+Pixels(12));}

    const string OoklaChoice="ookla-1.3.0";
    string SpeedNetwork {get{return tray.Preview?"":Program.Setting("SpeedTestNetwork","");}}
    bool SaveSpeedNetwork(bool enabled){
        if(tray.Preview)return true;
        try{Program.Save("SpeedTestNetwork",enabled?OoklaChoice:"builtin");return true;}
        catch(UnauthorizedAccessException){}
        catch(System.IO.IOException){}
        MessageBox.Show(this,"Couldn’t save the server choice.","Speed test");
        return false;
    }
    void SpeedInformation(string text){
        var description=Label(text,0,28,BodyWidth,BodyHeight-73,9,false,body);
        description.ForeColor=muted;
        string[] paths={"eula","terms","privacy"},names={"Licence","Terms","Privacy"};
        int width=(BodyWidth-16)/3;
        for(int i=0;i<paths.Length;i++){
            string url="https://www.speedtest.net/about/"+paths[i];
            Button(names[i],i*(width+8),BodyHeight-38,width,34,()=>{
                if(tray.Preview)return;
                try{Process.Start(new ProcessStartInfo(url){UseShellExecute=true});}
                catch(System.ComponentModel.Win32Exception){MessageBox.Show(this,"Open "+url+" in your browser.","Speed test");}
            },body);
        }
    }
    void SpeedServers(){
        bool enabled=SpeedNetwork!="builtin";
        header.Describe("Speed test","Servers","",enabled?"Speedtest.net · Auto":"Built-in servers · Auto","network");
        Label(enabled?"Use built-in servers?":"Use Speedtest.net?",0,0,BodyWidth,26,11,true,body);
        SpeedInformation(enabled?
            "Compare short transfers to choose download and upload servers separately. This changes the tray and dashboard.":
            "Ookla picks a nearby server for the tray and dashboard. The first test downloads its CLI for personal, non-commercial use. By agreeing, you accept its licence and terms and share your IP, device and test data with Ookla.");
        Primary(enabled?"Use built-in servers":"Agree & use",()=>{
            if(SaveSpeedNetwork(!enabled))Open("connection");
        });
    }
    void FirstSpeedTest(){
        var last=tray.LastSpeedTest;
        if(last==null){
            header.Describe("Speed test","Ready to test","","Speedtest.net · Auto","network");
            Label("Download, upload and latency",0,0,BodyWidth,26,11,true,body);
        }else{
            string date=last.Completed.ToString("d MMM yyyy 'at' hh:mm tt",System.Globalization.CultureInfo.InvariantCulture);
            header.Describe("Speed test","Last test","",date,"network");
            Label("↓ "+TrayMetricCard.Number(last.Result["download_mbps"],true)+"   ↑ "+
                TrayMetricCard.Number(last.Result["upload_mbps"],true)+" Mbps   ·   "+
                TrayMetricCard.Number(last.Result["idle_ms"],false)+" ms   ·   "+last.Result["grade"],
                0,0,BodyWidth,26,10,true,body);
        }
        SpeedInformation("Your first Speedtest.net test downloads Ookla’s client for personal, non-commercial use. By starting, you accept its licence and terms and consent to sharing your IP address, device details and test data with Ookla.");
        Primary("Start test",()=>{
            if(SpeedNetwork!="builtin"&&!SaveSpeedNetwork(true))return;
            tray.Run("connection",null,false);
        },"play");
    }
    void Connection(){
        string network=SpeedNetwork;
        if(network!="builtin"&&network!=OoklaChoice&&(displayedJob==null||displayedJob==tray.LastSpeedTest)){
            FirstSpeedTest();return;
        }
        header.Describe("Speed test","Ready to test","",network=="builtin"?"Built-in servers · Auto":"Speedtest.net · Auto","network");
        string[] keys={"download_mbps","upload_mbps","idle_ms","grade"};
        string[] labels={"Download","Upload","Latency","Bufferbloat"};
        string[] icons={"download","upload","latency","grade"};
        int step=Math.Min(40,(BodyHeight-37)/4);
        for(int i=0;i<keys.Length;i++){
            var card=new TrayMetricCard(labels[i],null,"",icons[i],tray.Accent);
            card.Ready=!tray.Jobs.ContainsKey("connection");
            if(card.Ready)card.AccessibleName=labels[i]+", ready to test";
            card.SetBounds(0,Pixels(i*step),Pixels(BodyWidth),Pixels((i+1)*step)-Pixels(i*step));
            body.Controls.Add(card);connectionCards[keys[i]]=card;
        }
        detailMessage=Label("Measures speed and delay under load.",0,step*4,BodyWidth,BodyHeight-step*4-5,9,false,body);
        detailMessage.ForeColor=muted;detailMessage.AutoEllipsis=true;
        loading=Activity(BodyHeight-5,Highlight);loading.Visible=false;
        Primary("Start test",()=>tray.Run("connection",null,false),"play");
        UpdateConnection();
    }
    void UpdateConnection(){
        Job job;if(!tray.Jobs.TryGetValue("connection",out job))return;
        secondaryFooter.Enabled=!job.Running;
        object fields;
        var liveFields=job.Running&&job.Result!=null&&job.Result.TryGetValue("live_fields",out fields)
            ?fields as System.Collections.IEnumerable:null;
        foreach(var pair in connectionCards){
            object value=null;
            bool found=job.Result!=null&&job.Result.TryGetValue(pair.Key,out value);
            string phase=pair.Key=="download_mbps"?"download":pair.Key=="upload_mbps"?"upload":pair.Key=="idle_ms"?"idle":"grade";
            string unit=phase=="idle"?"ms · Idle":phase=="grade"?"":"Mbps";
            var card=pair.Value;
            card.Ready=false;
            card.Samples=phase=="download"?job.Down:phase=="upload"?job.Up:null;
            if(phase=="download"||phase=="upload"){
                object server;
                card.Server=job.Result!=null&&job.Result.TryGetValue(phase+"_server",out server)
                    ?Convert.ToString(server).Replace("Clouvider ",""):"";
                if(card.Server.Length>0)unit+=" · "+card.Server;
            }
            bool live=false;
            if(liveFields!=null)foreach(object field in liveFields)if(Convert.ToString(field)==pair.Key){live=true;break;}
            bool testing=(job.Message??"").IndexOf(phase,StringComparison.OrdinalIgnoreCase)>=0;
            card.UpdateValue(value,unit,job.Running&&!found,testing,live);
        }
        string status="Bufferbloat is lag under load. A+ is best.";
        if(job.Running)status=job.Message??"Testing connection…";
        else if(job.Failed||job.Result==null)status=job.Message;
        else if(job.Result.ContainsKey("error"))status=Convert.ToString(job.Result["error"]);
        else if(job.Result.ContainsKey("download_error")&&job.Result.ContainsKey("upload_error"))status="Speed test unavailable. Please test again.";
        else if(job.Result.ContainsKey("download_error"))status="Download unavailable. Please test again.";
        else if(job.Result.ContainsKey("upload_error"))status="Upload unavailable. Please test again.";
        else{
            string down=connectionCards["download_mbps"].Server,up=connectionCards["upload_mbps"].Server;
            if(!String.IsNullOrEmpty(down)&&!String.IsNullOrEmpty(up))
                status=down==up?"Server · "+down:"Down · "+down+"   Up · "+up;
        }
        if(!job.Running&&!job.Failed&&Has(job,"fallback"))status="Speedtest.net unavailable. Used built-in servers.";
        if(detailMessage!=null)detailMessage.Text=status;
        if(loading!=null)loading.Visible=job.Running;

        string title=job.Running?"Testing connection":job.Failed||job.Result==null||Has(job,"error")?"Test interrupted":
            Has(job,"download_error")||Has(job,"upload_error")?"Partial results":"Test complete";
        string note=job.Running?"Measuring your network":"Download, upload and latency";
        if(job.Running&&status.IndexOf("upload",StringComparison.OrdinalIgnoreCase)>=0)title="Testing upload";
        if(job.Running&&status.IndexOf("download",StringComparison.OrdinalIgnoreCase)>=0)title="Testing download";
        string serverName=connectionCards[title=="Testing upload"?"upload_mbps":"download_mbps"].Server;
        if(!String.IsNullOrEmpty(serverName))note="Server · "+serverName;
        if(job==tray.LastSpeedTest){
            title="Last test";
            note=job.Completed.ToString("d MMM yyyy 'at' hh:mm tt",System.Globalization.CultureInfo.InvariantCulture);
        }
        header.Describe("Speed test",title,"",note,"network");
        Primary(job.Running?"Testing…":"Test again",()=>tray.Run("connection",null,false),job.Running?"":"refresh",!job.Running);
    }
    void OpenDriverLink(string url,string vendor){
        if(!DriverLinks.IsOfficial(url,vendor))return;
        if(tray.Preview)return;
        try{Process.Start(new ProcessStartInfo(url){UseShellExecute=true});}
        catch(Exception ex){MessageBox.Show(this,"Could not open the driver page. "+ex.Message,"GPU drivers",MessageBoxButtons.OK,MessageBoxIcon.Information);}
    }

    TrayActivityIndicator Activity(int y,Color colour){
        var band=new TrayActivityIndicator(colour);
        band.SetBounds(Pixels(4),Pixels(y),Pixels(BodyWidth-8),Pixels(5));body.Controls.Add(band);return band;
    }
    void UpdateLoading(Job job){
        var message=job.Message;
        if(String.IsNullOrWhiteSpace(message)||message=="Working…")message=Job.Starting(page);
        if(page=="drivers"&&loading!=null){
            string phase=message.StartsWith("Downloading",StringComparison.OrdinalIgnoreCase)?"Downloading driver":
                message.StartsWith("Checking",StringComparison.OrdinalIgnoreCase)?"Driver check":"Preparing installer";
            header.Describe("GPU drivers",phase,"","You can switch tools","gpu");
        }
        if(detailMessage.Text!=message){
            detailMessage.Text=message;
            if(loading!=null){
                FitMessage(detailMessage);
                detailMessage.Height=Math.Min(Pixels(BodyHeight-28),detailMessage.Height);
                detailMessage.Top=(Pixels(BodyHeight)-detailMessage.Height)/2-Pixels(8);detailMessage.AutoEllipsis=true;
                loading.Top=detailMessage.Bottom+Pixels(8);
            }
        }
        if(loading!=null)loading.Report(message);
    }

    int DriverHeight(Job job){
        int count=0,height=0;
        foreach(Data gpu in Rows(job,"gpus")){
            count++;height+=TrayGpuCard.HeightFor(gpu,this,BodyWidth)+6;
            if(DriverLinks.UpdateUrl(gpu)!=null)height+=38;
        }
        return count<2?200:height+32;
    }
    void ShowDriverRows(Job job){
        var gpus=new List<Data>(Rows(job,"gpus"));
        int y=0;bool single=gpus.Count==1;
        bool opensInstaller=false;
        string title=gpus.Count==0?"No GPU found":"Driver status",note="Graphics drivers";
        foreach(Data gpu in gpus){
            var card=new TrayGpuCard(gpu,job.Running,job.Failed){Featured=single};
            int height=single?Math.Max(96,BodyHeight-65):TrayGpuCard.HeightFor(gpu,this,BodyWidth);
            if(single){
                title=card.StatusText;
                note=gpu.ContainsKey("vendor")?Convert.ToString(gpu["vendor"])+" graphics driver":"Graphics driver";
            }
            card.SetBounds(0,Pixels(y),Pixels(BodyWidth),Pixels(height));body.Controls.Add(card);y+=height;
            string url=DriverLinks.UpdateUrl(gpu);
            if(url!=null){
                string vendor=gpu.ContainsKey("vendor")?Convert.ToString(gpu["vendor"]):"";
                bool direct=vendor!="AMD"&&gpu.ContainsKey("url")&&url==Convert.ToString(gpu["url"]);
                opensInstaller=single&&direct;
                Action download=()=>{
                    if(direct)tray.Run("drivers",new {name=gpu["name"],version=gpu["latest"]},false);
                    else OpenDriverLink(url,vendor);
                };
                string caption=direct?"Download driver":"Open "+vendor+" drivers";
                if(single)Primary(caption,download,direct?"download":"open",!job.Running&&!job.Failed);
                else{
                    var button=Button(caption,0,y,BodyWidth,32,download,body,true);
                    button.Enabled=!job.Running&&!job.Failed;y+=38;
                }
            }
            y+=6;
        }
        header.Describe("GPU drivers",job.Running?"Checking drivers":job.Failed?"Last result":title,"",note,"gpu");
        if(gpus.Count==0)y=BodyHeight/2-16;
        string status=job.Failed?"Couldn’t refresh. Showing the last check.":gpus.Count==0?"No supported GPU detected.":
            opensInstaller?
            "The installer opens after the download. You choose when to install.":
            job.Completed==default(DateTime)?"Driver check complete":"Last checked at "+job.Completed.ToString("hh:mm tt",System.Globalization.CultureInfo.InvariantCulture);
        detailMessage=Label(status,0,y,BodyWidth,Math.Max(22,BodyHeight-y),9,false,body);
        detailMessage.AutoEllipsis=true;detailMessage.ForeColor=job.Failed?Color.FromArgb(255,191,120):muted;
        if(job.Running)UpdateLoading(job);
        if(gpus.Count==0||job.Failed)Primary("Check again",RefreshPage,"refresh",!job.Running);
    }
}
}
