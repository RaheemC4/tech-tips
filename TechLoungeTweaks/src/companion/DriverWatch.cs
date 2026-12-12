using Microsoft.Win32;
using Microsoft.Win32.SafeHandles;
using System;
using System.Collections.Generic;
using System.Net;
using System.Runtime.InteropServices;
using System.Threading;

namespace TechLounge {
// The tray owns all alerts. No WebView, PowerShell or Python worker is
// needed until someone explicitly asks to download the driver.
sealed class DriverWatch:IDisposable {
    readonly Timer poll,refresh;
    readonly object gate=new object();
    int failures;
    bool disposed;
    RegistryKey displayClass;
    AutoResetEvent changed;
    RegisteredWaitHandle listener;
    [DllImport("advapi32.dll")]
    static extern int RegNotifyChangeKeyValue(SafeRegistryHandle key,bool subtree,uint filter,SafeWaitHandle signal,bool async);

    internal DriverWatch(){
        refresh=new Timer(Refresh,null,Timeout.Infinite,Timeout.Infinite);
        poll=new Timer(Check,null,Timeout.Infinite,Timeout.Infinite);
        SystemEvents.DisplaySettingsChanged+=DisplayChanged;
        poll.Change(1000,Timeout.Infinite);
    }
    void DisplayChanged(object sender,EventArgs e){lock(gate)if(!disposed)refresh.Change(500,Timeout.Infinite);}

    // Only subscribe while a notification could need removal. Windows updates
    // the display class even when the driver was installed by another app.
    void Listen(bool needed){
        if(!needed){StopListening();return;}
        if(displayClass!=null)return;
        displayClass=Registry.LocalMachine.OpenSubKey(@"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}");
        if(displayClass==null)return;
        changed=new AutoResetEvent(false);
        listener=ThreadPool.RegisterWaitForSingleObject(changed,(s,t)=>{
            lock(gate){
                if(disposed||s!=changed)return;
                Arm();
                refresh.Change(500,Timeout.Infinite);
            }
        },changed,Timeout.Infinite,false);
        Arm();
    }
    void Arm(){
        const uint threadAgnostic=0x10000000, name=1, lastSet=4;
        if(RegNotifyChangeKeyValue(displayClass.Handle,true,threadAgnostic|name|lastSet,changed.SafeWaitHandle,true)!=0)StopListening();
    }
    void StopListening(){
        if(listener!=null){listener.Unregister(null);listener=null;}
        if(displayClass!=null){displayClass.Dispose();displayClass=null;}
        if(changed!=null){changed.Dispose();changed=null;}
    }
    internal static bool Applicable(DriverNotice notice,Dictionary<string,int> cards){
        int installed;
        return notice.Card!=null && cards.TryGetValue(notice.Card,out installed)
            && installed>0 && DriverFeed.Number(notice.Version)>installed;
    }
    internal static bool Newer(int installed,string latest,DriverNotice last){
        int next=DriverFeed.Number(latest);
        return installed>0 && next>installed && next>DriverFeed.Number(last.Version);
    }
    void Dismiss(DriverNotice notice){
        DriverToast.Remove();
        notice.Token=null;
        notice.Save();
        StopListening();
    }
    DriverNotice Reconcile(Dictionary<string,int> cards){
        var prior=DriverNotice.Load();
        if(prior.Pending && !Applicable(prior,cards))Dismiss(prior);
        else Listen(prior.Pending);
        return prior;
    }
    void Refresh(object state){
        try{lock(gate)if(!disposed)Reconcile(DriverFeed.Adapters());}
        catch(Exception){/* The next scheduled check also reconciles locally. */}
    }
    internal DriverNotice TakeClick(string uri){
        lock(gate){
            if(disposed)return null;
            var notice=Reconcile(DriverFeed.Adapters());
            if(!notice.Matches(uri))return null;
            Dismiss(notice);
            return notice;
        }
    }
    void Check(object state){
        int seconds=60;
        try{
            var cards=DriverFeed.Adapters();
            DriverNotice last;
            lock(gate){
                if(disposed)return;
                last=Reconcile(cards);
            }
            if(cards.Count==0){seconds=900;return;}
            var queried=new HashSet<string>();
            foreach(var card in cards){
                var url=DriverFeed.Lookup(card.Key);
                if(!queried.Add(url))continue;
                string link;
                string version=DriverFeed.Check(url,out link);
                if(!Newer(card.Value,version,last)||!DriverFeed.Published(link))continue;
                lock(gate){
                    if(disposed)return;
                    var notice=new DriverNotice{Card=card.Key,Version=version,Token=Guid.NewGuid().ToString("N")};
                    // Installation may have finished while we were online.
                    if(Applicable(notice,DriverFeed.Adapters()) && DriverToast.Show(notice)){
                        notice.Save();
                        Listen(true);
                    }
                }
                break;
            }
            failures=0;
        }catch(Exception ex){
            var web=ex as WebException;
            if(web!=null && web.Response!=null)web.Response.Dispose();
            failures=Math.Min(6,failures+1);
            seconds=Math.Min(900,30<<(failures-1));
        }finally{
            lock(gate)if(!disposed)poll.Change(seconds*1000,Timeout.Infinite);
        }
    }
    public void Dispose(){
        lock(gate){
            disposed=true;
            SystemEvents.DisplaySettingsChanged-=DisplayChanged;
            poll.Dispose();refresh.Dispose();StopListening();
        }
    }
}
}
