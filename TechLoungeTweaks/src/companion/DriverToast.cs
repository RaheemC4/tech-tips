using System;
using System.IO;
using System.Security;
using System.Text.RegularExpressions;
using System.Threading;
using Windows.Data.Xml.Dom;
using Windows.UI.Notifications;

namespace TechLounge {
sealed class DriverNotice {
    public string Card,Version,Token;
    public bool BannerShown;
    public bool Pending{get{return !String.IsNullOrEmpty(Token);}}
    internal bool Amd{get{return RadeonFeed.Lookup(Card)!=null;}}
    internal int Number{get{return Amd?RadeonFeed.Number(Version):DriverFeed.Number(Version);}}
    internal string Title{get{return (Amd?"AMD Adrenalin ":"NVIDIA driver ")+Version+" is available";}}
    static string Key(bool amd){return amd?"AmdDriverNotice":"DriverNotice";}
    public static DriverNotice Load(bool amd=false){
        string json=Program.Setting(Key(amd),"");
        try{return Program.Json.Deserialize<DriverNotice>(json)??new DriverNotice();}
        catch(ArgumentException){return new DriverNotice();}
        catch(InvalidOperationException){return new DriverNotice();}
    }
    public void Save(){Program.Save(Key(Amd),Program.Json.Serialize(this));}
    public bool Matches(string uri){
        return Pending && Regex.IsMatch(Token,"^[a-f0-9]{32}$") &&
            ((!Amd&&uri==DriverToast.Download+Token)||uri==DriverToast.Review+Token);
    }
}

static class DriverToast {
    internal const string Id="TechLounge.Tweaks",Download="techloungetweaks://download/",Review="techloungetweaks://drivers/";
    const string Group="drivers";
    static string Tag(bool amd){return amd?"radeon":"geforce";}
    internal static XmlDocument Content(DriverNotice notice,bool preview=false){
        var xml=new XmlDocument();
        string title=preview?"NVIDIA driver update preview":notice.Title;
        string button=preview||notice.Amd?Review:Download;
        string caption=notice.Amd?"View AMD driver":"Download now";
        // No reminder scenario, priority request, sound, or foreground window.
        xml.LoadXml("<toast duration=\"short\" activationType=\"protocol\" launch=\""+Review+notice.Token+"\">"+
            "<visual><binding template=\"ToastGeneric\"><text>"+SecurityElement.Escape(title)+"</text>"+
            "<text>"+SecurityElement.Escape(notice.Card)+"</text></binding></visual>"+
            "<actions><action content=\""+caption+"\" activationType=\"protocol\" arguments=\""+button+notice.Token+"\"/></actions>"+
            "<audio silent=\"true\"/></toast>");
        return xml;
    }
    internal static bool Preview(){
        return Show(new DriverNotice{Card="Click to view GPU drivers. This test won’t download anything.",Token=Guid.NewGuid().ToString("N")},true);
    }
    internal static bool Show(DriverNotice notice,bool preview=false){
        var notifier=ToastNotificationManager.CreateToastNotifier(Id);
        try{if(notifier.Setting!=NotificationSetting.Enabled)return false;}
        catch(Exception ex){
            // This identity has no settings record until Windows accepts the
            // first toast. Show still honours Windows notification preferences.
            if(ex.HResult!=unchecked((int)0x80070490))throw;
        }
        // The tray draws the visible banner. Keep one actionable copy per vendor
        // in Windows notification history without putting two popups on screen.
        var toast=new ToastNotification(Content(notice,preview)){Tag=Tag(notice.Amd),Group=Group,SuppressPopup=!preview};
        if(preview){
            // Never invent a newer driver or overwrite a real pending notification.
            var expires=DateTimeOffset.UtcNow.AddMinutes(15);
            toast.Tag="preview";toast.Group="test";toast.ExpirationTime=expires;
            Program.Save("DriverPreview",expires.UtcTicks+"|"+notice.Token);
        }
        notifier.Show(toast);
        return true;
    }
    internal static void Remove(bool amd=false){
        try{ToastNotificationManager.History.Remove(Tag(amd),Group,Id);}
        catch(Exception ex){if(ex.HResult!=unchecked((int)0x80070490))throw;} // Already removed by Windows.
    }
    internal static void RemovePreview(){
        Program.Save("DriverPreview","");
        try{ToastNotificationManager.History.Remove("preview","test",Id);}
        catch(Exception){/* Cleanup cannot block a read-only preview. */}
    }

    internal static bool MatchesPreview(string uri,string saved){
        var parts=saved.Split('|');
        long expires;
        return parts.Length==2 && long.TryParse(parts[0],out expires) && expires>DateTime.UtcNow.Ticks &&
            Regex.IsMatch(parts[1],@"\A[a-f0-9]{32}\z") && uri==Review+parts[1];
    }
    internal static bool IsPreview(string uri){return MatchesPreview(uri,Program.Setting("DriverPreview",""));}

    // A public protocol can be invoked by a browser. Only a click for the
    // outstanding random token is accepted. It can never supply a file or URL.
    internal static int Activate(string uri){
        if(!DriverNotice.Load().Matches(uri)&&!DriverNotice.Load(true).Matches(uri)&&!IsPreview(uri))return 1;
        for(int i=0;i<50;i++){
            EventWaitHandle click;
            if(EventWaitHandle.TryOpenExisting("Local\\TechLoungeDriverClick-"+Program.Sid,out click)){
                using(click){Program.Save("DriverClick",uri);click.Set();}
                return 0;
            }
            if(i==0)Program.Start(Path.Combine(Program.Current,"TechLounge.exe"),"--tray");
            Thread.Sleep(100);
        }
        return 1;
    }
}
}
