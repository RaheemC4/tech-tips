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
    public bool Pending{get{return !String.IsNullOrEmpty(Token);}}
    public static DriverNotice Load(){
        string json=Program.Setting("DriverNotice","");
        try{return Program.Json.Deserialize<DriverNotice>(json)??new DriverNotice();}
        catch(ArgumentException){return new DriverNotice();}
        catch(InvalidOperationException){return new DriverNotice();}
    }
    public void Save(){Program.Save("DriverNotice",Program.Json.Serialize(this));}
    public bool Matches(string uri){
        return Pending && Regex.IsMatch(Token,"^[a-f0-9]{32}$") &&
            (uri==DriverToast.Download+Token||uri==DriverToast.Review+Token);
    }
}

static class DriverToast {
    internal const string Id="TechLounge.Tweaks",Download="techloungetweaks://download/",Review="techloungetweaks://drivers/";
    const string Tag="geforce",Group="drivers";
    internal static XmlDocument Content(DriverNotice notice){
        var xml=new XmlDocument();
        // No reminder scenario, priority request, sound, or foreground window.
        xml.LoadXml("<toast duration=\"short\" activationType=\"protocol\" launch=\""+Review+notice.Token+"\">"+
            "<visual><binding template=\"ToastGeneric\"><text>NVIDIA driver "+SecurityElement.Escape(notice.Version)+" is available</text>"+
            "<text>"+SecurityElement.Escape(notice.Card)+"</text></binding></visual>"+
            "<actions><action content=\"Download now\" activationType=\"protocol\" arguments=\""+Download+notice.Token+"\"/></actions>"+
            "<audio silent=\"true\"/></toast>");
        return xml;
    }
    internal static bool Show(DriverNotice notice){
        var notifier=ToastNotificationManager.CreateToastNotifier(Id);
        try{if(notifier.Setting!=NotificationSetting.Enabled)return false;}
        catch(Exception ex){
            // This identity has no settings record until Windows accepts the
            // first toast. Show still honours Windows notification preferences.
            if(ex.HResult!=unchecked((int)0x80070490))throw;
        }
        notifier.Show(new ToastNotification(Content(notice)){Tag=Tag,Group=Group});
        return true;
    }
    internal static void Remove(){ToastNotificationManager.History.Remove(Tag,Group,Id);}

    // A public protocol can be invoked by a browser. Only a click for the
    // outstanding random token is accepted. It can never supply a file or URL.
    internal static int Activate(string uri){
        if(!DriverNotice.Load().Matches(uri))return 1;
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
