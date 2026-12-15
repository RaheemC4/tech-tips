using System;
using System.Diagnostics;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using System.Windows.Forms;

namespace TechLounge {
static class TrayShell {
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern IntPtr FindWindow(string cls,string text);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] internal static extern IntPtr FindWindowEx(IntPtr parent,IntPtr after,string cls,string text);
    [DllImport("user32.dll")] internal static extern bool IsWindowVisible(IntPtr hwnd);
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr hwnd,out uint pid);
    [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(Point point);
    [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr hwnd,int flag);
    [DllImport("user32.dll")] static extern bool PostMessage(IntPtr hwnd,int message,IntPtr w,IntPtr l);
    [DllImport("user32.dll")] internal static extern bool SetForegroundWindow(IntPtr hwnd);

    internal static uint Owner(IntPtr window){
        uint pid;
        return GetWindowThreadProcessId(window,out pid)==0 ? 0 : pid;
    }

    // Windows 11's hidden-icons flyout can outlive a foreground change. Only
    // address its own XAML input site. Never send a system-wide keystroke.
    internal static async Task<bool> DismissOverflow(Point point){
        var panel=FindWindow("TopLevelWindowForOverflowXamlIsland",null);
        if(panel==IntPtr.Zero || !IsWindowVisible(panel))return true;
        var foreground=GetForegroundWindow();
        if(foreground!=panel && GetAncestor(WindowFromPoint(point),2)!=panel)return true;
        var shell=FindWindow("Shell_TrayWnd",null);
        uint pid=Owner(shell);
        if(pid==0 || Owner(panel)!=pid)return true;
        var bridge=FindWindowEx(panel,IntPtr.Zero,"Windows.UI.Composition.DesktopWindowContentBridge",null);
        if(bridge==IntPtr.Zero)return true;
        var site=FindWindowEx(bridge,IntPtr.Zero,"Windows.UI.Input.InputSite.WindowClass",null);
        if(site==IntPtr.Zero || Owner(site)!=pid)return true;
        if(!PostMessage(site,0x100,new IntPtr(27),new IntPtr(0x10001)))return true;
        PostMessage(site,0x101,new IntPtr(27),new IntPtr(unchecked((int)0xc0010001)));
        var watch=Stopwatch.StartNew();
        while(IsWindowVisible(panel) && watch.ElapsedMilliseconds<280)await Task.Delay(12);
        var now=GetForegroundWindow();
        return now==IntPtr.Zero || now==foreground || Owner(now)==pid;
    }
}
}
