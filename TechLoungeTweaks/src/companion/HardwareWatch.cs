
using System;
using System.Runtime.InteropServices;
using System.Threading;

namespace TechLounge {
// PnP callbacks do no I/O. A single short-lived worker handles a burst.
sealed class HardwareWatch : IDisposable {
    [UnmanagedFunctionPointer(CallingConvention.Winapi)]
    internal delegate uint Callback(IntPtr handle,IntPtr context,uint action,IntPtr data,uint size);
    [DllImport("cfgmgr32.dll")] static extern uint CM_Register_Notification(
        uint[] filter,IntPtr context,Callback callback,out IntPtr handle);
    [DllImport("cfgmgr32.dll")] static extern uint CM_Unregister_Notification(IntPtr handle);
    internal static IntPtr Subscribe(Callback handler) {
        var filter=new uint[104]; // CM_NOTIFY_FILTER, all device instances
        filter[0]=416;filter[1]=2;filter[2]=2;
        IntPtr handle;
        return CM_Register_Notification(filter,IntPtr.Zero,handler,out handle)==0?handle:IntPtr.Zero;
    }
    internal static void Unsubscribe(IntPtr handle) {
        if(handle!=IntPtr.Zero && CM_Unregister_Notification(handle)!=0)
            System.Diagnostics.Trace.WriteLine("Could not release hardware notifications.");
    }
    readonly object gate=new object();
    readonly Callback callback;
    readonly EventWaitHandle options;
    readonly RegisteredWaitHandle reload;
    readonly Timer timer;
    readonly Action<int,int> report;
    IntPtr registration;
    bool enabled,stopped,busy,dirty;
    internal HardwareWatch(Action<int,int> feedback) {
        report=feedback;
        callback=Changed;
        timer=new Timer(Scan,null,Timeout.Infinite,Timeout.Infinite);
        options=new EventWaitHandle(false,EventResetMode.AutoReset,"Local\\TechLoungeHardwareOptions-"+Program.Sid);
        reload=ThreadPool.RegisterWaitForSingleObject(options,(s,t)=>Configure(),null,-1,false);
        Configure();
    }
    uint Changed(IntPtr handle,IntPtr context,uint action,IntPtr data,uint size) {
        lock(gate)if(!stopped && enabled) {
            dirty=true;
            if(!busy)timer.Change(900,Timeout.Infinite);
        }
        return 0;
    }
    void Configure() {
        IntPtr old=IntPtr.Zero;
        lock(gate) {
            if(stopped)return;
            bool want=Program.Setting("Hardwaremonitor","0")=="1";
            if(want==enabled)return;
            if(want) {
                registration=Subscribe(callback);
                if(registration==IntPtr.Zero){report(-1,0);return;}
                enabled=dirty=true;
                timer.Change(1500,Timeout.Infinite);
            } else {
                enabled=dirty=false;
                old=registration;registration=IntPtr.Zero;
                timer.Change(Timeout.Infinite,Timeout.Infinite);
                report(0,0);
            }
        }
        Unsubscribe(old);
    }
    async void Scan(object state) {
        lock(gate) {
            if(stopped || !enabled || busy)return;
            busy=true;dirty=false;
        }
        int delay=1500;
        try {
            if(PlayWatch.Defer()) {
                delay=60000;
                lock(gate)dirty=true;
                return;
            }
            var result=await Tray.CallWorker("hardware-scan",null,false);
            int issues=Convert.ToInt32(result["issues"]),alerts=Convert.ToInt32(result["alerts"]);
            lock(gate)if(!stopped && enabled)report(issues,Program.Setting("Hardwarenotify","0")=="1"?alerts:0);
        }catch(Exception){
            lock(gate)if(!stopped && enabled)report(-1,0);
        }finally{
            lock(gate){
                busy=false;
                if(!stopped && enabled && dirty)timer.Change(delay,Timeout.Infinite);
            }
        }
    }
    public void Dispose() {
        IntPtr old;
        lock(gate){
            stopped=true;old=registration;registration=IntPtr.Zero;
            timer.Dispose();reload.Unregister(null);options.Dispose();
        }
        Unsubscribe(old);
    }
}
}
