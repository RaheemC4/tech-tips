using Microsoft.Win32;
using Microsoft.Win32.SafeHandles;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Net;
using System.Runtime.InteropServices;
using System.Threading;

namespace TechLounge {
enum DriverStatus { Checking, Current, Update, Manual, Unavailable }

// The tray owns all alerts. No WebView, PowerShell or Python worker is
// needed until someone explicitly asks to download the driver.
sealed class DriverWatch:IDisposable {
    readonly Timer poll,refresh;
    readonly object gate=new object();
    readonly Action<DriverStatus> report;
    Dictionary<string,int> versions=new Dictionary<string,int>();
    readonly Action<DriverNotice> show;
    readonly Dictionary<bool,int> announced=new Dictionary<bool,int>();
    int failures;
    bool disposed;
    RegistryKey displayClass;
    AutoResetEvent changed;
    RegisteredWaitHandle listener;
    [DllImport("advapi32.dll")]
    static extern int RegNotifyChangeKeyValue(SafeRegistryHandle key,bool subtree,uint filter,SafeWaitHandle signal,bool async);

    internal DriverWatch(Action<DriverStatus> report,Action<DriverNotice> show,bool handoff){
        this.show=show;
        // A silent upgrade resumes this session. A normal start intentionally
        // forgets last session's reminders, even when the version is unchanged.
        if(handoff)foreach(bool amd in new[]{false,true}){
            var last=DriverNotice.Load(amd);
            if(last.BannerShown)announced[amd]=last.Number;
        }
        this.report=report;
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
            && installed>0 && notice.Number>installed;
    }
    internal static bool Newer(int installed,int latest,int shown){
        return installed>0 && latest>installed && latest>shown;
    }
    internal void BannerShown(DriverNotice notice){
        lock(gate)if(!disposed&&DriverNotice.Load(notice.Amd).Token==notice.Token){
            notice.BannerShown=true;
            notice.Save();
        }
    }
    // A dismissed toast still describes an available update. Only the
    // installed version and a verified feed result determine the Home status.
    internal static DriverStatus Summary(Dictionary<string,int> cards,Dictionary<string,int> latest){
        if(cards.Count==0)return DriverStatus.Manual;
        var result=DriverStatus.Current;
        foreach(var card in cards){
            int version;
            var url=DriverFeed.Lookup(card.Key);
            if(url==null||card.Value<=0||!latest.TryGetValue(url,out version)||version<=0)result=DriverStatus.Unavailable;
            else if(version>card.Value)return DriverStatus.Update;
        }
        return result;
    }
    static void Dismiss(DriverNotice notice){
        DriverToast.Remove(notice.Amd);
        notice.Token=null;
        notice.Save();
    }
    DriverNotice Reconcile(Dictionary<string,int> cards,string click=null){
        bool pending=false;
        DriverNotice accepted=null;
        foreach(bool amd in new[]{false,true}){
            var prior=DriverNotice.Load(amd);
            if(!prior.Pending)continue;
            if(!Applicable(prior,cards))Dismiss(prior);
            else if(click!=null&&prior.Matches(click)){
                Dismiss(prior);
                accepted=prior;
            }else pending=true;
        }
        Listen(pending);
        return accepted;
    }
    void Refresh(object state){
        try{
            lock(gate){
                if(disposed)return;
                var cards=DriverFeed.Adapters();
                Reconcile(cards);
                if(versions.Count>0)report(Summary(cards,versions));
            }
        }catch(Exception){/* The next scheduled check also reconciles locally. */}
    }
    internal DriverNotice TakeClick(string uri){
        lock(gate){
            if(disposed)return null;
            return Reconcile(DriverFeed.Adapters(),uri);
        }
    }
    internal void DescribeRadeon(Dictionary<string,object> data){
        object gpus;
        if(!data.TryGetValue("gpus",out gpus)||!(gpus is System.Collections.IEnumerable))return;
        foreach(var item in (System.Collections.IEnumerable)gpus){
            var gpu=item as Dictionary<string,object>;
            if(gpu==null||!gpu.ContainsKey("name"))continue;
            string name=Convert.ToString(gpu["name"]),url=RadeonFeed.Lookup(name);
            if(url==null)continue;
            int latest,installed;
            lock(gate)if(!versions.TryGetValue(url,out latest)||latest<=0)continue;
            if(!DriverFeed.Adapters().TryGetValue(name,out installed)||installed<=0)continue;
            gpu["installed"]=RadeonFeed.Format(installed);
            gpu["latest"]=RadeonFeed.Format(latest);
            gpu["status"]=installed<latest?"update":installed==latest?"current":"ahead";
        }
    }
    void Check(object state){
        if(PlayWatch.Defer()){
            lock(gate)if(!disposed)poll.Change(60000,Timeout.Infinite);
            return;
        }
        var latest=new Dictionary<string,int>();
        var status=DriverStatus.Unavailable;
        bool failed=false;
        try{
            var cards=DriverFeed.Adapters();
            lock(gate){
                if(disposed)return;
                Reconcile(cards);
            }
            // One request per model family. An unavailable provider must not mask
            // the result from a different GPU or a second adapter on the same feed.
            foreach(var family in cards.Where(c=>c.Value>0).GroupBy(c=>DriverFeed.Lookup(c.Key))){
                var card=family.OrderBy(c=>c.Value).First();
                string url=family.Key;
                try{
                    string link;
                    string version=DriverFeed.Check(url,out link);
                    var notice=new DriverNotice{Version=version,Card=card.Key};
                    int shown;
                    announced.TryGetValue(notice.Amd,out shown);
                    bool notify=Newer(card.Value,notice.Number,shown);
                    if(notify&&!notice.Amd&&!DriverFeed.Published(link)){failed=true;continue;}
                    latest[url]=notice.Number;
                    if(!notify)continue;
                    lock(gate){
                        if(disposed)return;
                        notice.Token=Guid.NewGuid().ToString("N");
                        if(!Applicable(notice,DriverFeed.Adapters())||!DriverToast.Show(notice))continue;
                        notice.Save();
                        announced[notice.Amd]=notice.Number;
                        Listen(true);
                        show(notice);
                    }
                }catch(WebException ex){
                    if(ex.Response!=null)ex.Response.Dispose();
                    failed=true;
                }catch(Exception){failed=true;}
            }
            status=Summary(DriverFeed.Adapters(),latest);
        }catch(Exception){failed=true;}
        finally{
            lock(gate)if(!disposed){
                failures=failed?Math.Min(6,failures+1):0;
                int seconds=failed?Math.Min(900,30<<(failures-1)):status==DriverStatus.Manual?900:300;
                versions=latest;
                poll.Change(seconds*1000,Timeout.Infinite);
                report(status);
            }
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
