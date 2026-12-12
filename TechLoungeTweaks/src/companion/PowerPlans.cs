using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;

namespace TechLounge {
// The popup only needs a read. Changes still go through the existing verified worker.
static class PowerPlans {
    const uint AccessScheme = 16, NoMoreItems = 259;
    const string ManagedUltimate = "c4b4b5f7-6c83-4b22-89d9-227f0831e32a";

    [DllImport("powrprof.dll")]
    static extern uint PowerGetActiveScheme(IntPtr root, out IntPtr scheme);
    [DllImport("powrprof.dll")]
    static extern uint PowerEnumerate(IntPtr root, IntPtr scheme, IntPtr subgroup,
        uint access, uint index, out Guid id, ref uint size);
    [DllImport("powrprof.dll")]
    static extern uint PowerReadFriendlyName(IntPtr root, ref Guid scheme, IntPtr subgroup,
        IntPtr setting, [Out] byte[] buffer, ref uint size);
    [DllImport("kernel32.dll")]
    static extern IntPtr LocalFree(IntPtr address);

    internal static Dictionary<string,object> Read() {
        IntPtr ptr;
        if(PowerGetActiveScheme(IntPtr.Zero,out ptr)!=0 || ptr==IntPtr.Zero)return null;
        Guid active;
        try { active=(Guid)Marshal.PtrToStructure(ptr,typeof(Guid)); }
        finally { LocalFree(ptr); }

        var plans=new List<Dictionary<string,object>>();
        var buffer=new byte[4096];
        bool found=false;
        for(uint index=0;;index++){
            Guid scheme;
            uint size=16;
            uint status=PowerEnumerate(IntPtr.Zero,IntPtr.Zero,IntPtr.Zero,AccessScheme,index,out scheme,ref size);
            if(status==NoMoreItems)break;
            if(status!=0 || size!=16)return null;
            size=(uint)buffer.Length;
            status=PowerReadFriendlyName(IntPtr.Zero,ref scheme,IntPtr.Zero,IntPtr.Zero,buffer,ref size);
            if(status!=0 || size>buffer.Length || size%2!=0)return null;
            string id=scheme.ToString();
            string name=Encoding.Unicode.GetString(buffer,0,(int)size).TrimEnd('\0');
            if(string.IsNullOrWhiteSpace(name))return null;
            if(id==ManagedUltimate)name="Ultimate Performance";
            plans.Add(new Dictionary<string,object>{{"id",id},{"name",name},{"active",scheme==active}});
            found|=scheme==active;
        }
        // Fall back to the worker if Windows returned a partial list.
        return found?new Dictionary<string,object>{{"plans",plans}}:null;
    }
}
}
