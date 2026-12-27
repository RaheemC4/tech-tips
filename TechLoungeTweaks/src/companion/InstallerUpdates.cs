using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Net;
using System.Net.Cache;
using System.Security.Cryptography;
using System.Security.Principal;
using System.Text.RegularExpressions;
using System.Windows.Forms;

namespace TechLounge {
static class InstallerUpdates {
    internal const string CurrentStatus="Your app is up to date.";
    const string Repo="https://github.com/RaheemC4/tech-tips/releases/download/";
    const long Limit=1024L*1024*1024;
    static void ValidateUrl(string url){
        var u=new Uri(url);string h=u.Host;
        if(u.Scheme!="https" || !u.IsDefaultPort || u.UserInfo!="" || !(h=="api.github.com"||h=="github.com"||h=="raw.githubusercontent.com"||h=="release-assets.githubusercontent.com"||h=="objects.githubusercontent.com"))throw new IOException("Unexpected update source.");
    }
    static HttpWebResponse Open(string url){
        for(int n=0;n<6;n++){
            ValidateUrl(url);var req=(HttpWebRequest)WebRequest.Create(url);req.UserAgent="TechLoungeTweaks-Companion";req.AllowAutoRedirect=false;req.Timeout=15000;req.ReadWriteTimeout=30000;
            req.CachePolicy=new RequestCachePolicy(RequestCacheLevel.NoCacheNoStore);
            var res=(HttpWebResponse)req.GetResponse();
            int status=(int)res.StatusCode;
            if(status>=300&&status<400){string next=res.Headers["Location"];res.Dispose();url=new Uri(new Uri(url),next).AbsoluteUri;continue;}
            return res;
        }throw new IOException("Too many update redirects.");
    }
    static Dictionary<string,object> Metadata(string url){using(var res=Open(url))using(var input=res.GetResponseStream())using(var memory=new MemoryStream()){
        Copy(input,memory,4*1024*1024);return Program.Json.Deserialize<Dictionary<string,object>>(System.Text.Encoding.UTF8.GetString(memory.ToArray()));
    }}
    static void Copy(Stream input,Stream output,long limit){var buffer=new byte[65536];long total=0;int n;while((n=input.Read(buffer,0,buffer.Length))>0){total+=n;if(total>limit)throw new IOException("Update exceeds size limit.");output.Write(buffer,0,n);}}
    internal static void VerifyAndExtract(string zip,string expected,string setup){
        using(var input=File.OpenRead(zip)){
            using(var sha=SHA256.Create()){
                string actual=BitConverter.ToString(sha.ComputeHash(input)).Replace("-","").ToLowerInvariant();
                if(actual!=expected)throw new IOException("Update checksum mismatch.");
            }
            input.Position=0;
            using(var archive=new ZipArchive(input,ZipArchiveMode.Read)){
                var entry=archive.GetEntry("TechLoungeTweaks-Setup.exe");
                if(entry==null||entry.Length>Limit)throw new IOException("Installer is missing.");
                using(var source=entry.Open())using(var output=new FileStream(setup,FileMode.CreateNew,FileAccess.Write,FileShare.None))
                    Copy(source,output,Limit);
            }
        }
    }
    public static bool FullAppRunning(){foreach(var p in Process.GetProcessesByName("TechLoungeTweaks")){using(p){try{if(p.SessionId==Process.GetCurrentProcess().SessionId)return true;}catch{ return true; }}}return false;}
    // A release can be visible on the repository feed before its asset is
    // public. Never relax either checksum to get past that window.
    internal static void VerifyRelease(Dictionary<string,object> release,string url,string expected){
        foreach(var raw in (System.Collections.IEnumerable)release["assets"]){
            var asset=(Dictionary<string,object>)raw;
            if(Convert.ToString(asset["browser_download_url"])==url && asset.ContainsKey("digest")
                && Convert.ToString(asset["digest"])=="sha256:"+expected)return;
        }
        throw new IOException("Release metadata is not consistent yet.");
    }
    static void Record(string trigger,string result,bool failed){
        // One bounded, local diagnostic. Never store a redirect URL or request data.
        try{
            string entry=DateTime.UtcNow.ToString("s")+"Z "+trigger+" "+result;
            Program.Save("LastUpdateCheck",entry);
            if(failed)Program.Save("LastUpdateFailure",entry);
        }
        catch(IOException){}catch(UnauthorizedAccessException){}catch(System.Security.SecurityException){}
    }
    internal static string Check(Tray tray,string trigger,out bool retry){
        string stage="preflight";
        try {
            string result=Run(tray,trigger,ref stage,out retry);
            Record(trigger,stage+" "+result,retry);
            return result;
        }catch(Exception ex){
            retry=true;
            var web=ex as WebException;
            var response=web==null?null:web.Response as HttpWebResponse;
            string reason=response!=null?"HTTP "+(int)response.StatusCode:web!=null?web.Status.ToString():ex.GetType().Name;
            if(web!=null && web.Response!=null)web.Response.Dispose();
            Record(trigger,stage+" "+reason,true);
            return "Update check unavailable. Will retry later.";
        }
    }
    static string Run(Tray tray,string trigger,ref string stage,out bool retry){
        retry=false;
        using(var identity=WindowsIdentity.GetCurrent()){
            if(new WindowsPrincipal(identity).IsInRole(WindowsBuiltInRole.Administrator))
                return "Start the tray as a standard user to install updates.";
        }
        if(tray.Preview)return "Preview: your app is up to date.";
        if(!File.Exists(Path.Combine(Program.Root,"current.txt")))return "Updates are available after installing the app.";
        ServicePointManager.SecurityProtocol=SecurityProtocolType.Tls12;
        stage="manifest";
        // Do not reuse a cached response from the publication window. Keep
        // cache keys shared by all clients checking within the same minute.
        string freshness="?check="+(DateTime.UtcNow.Ticks/TimeSpan.TicksPerMinute);
        var manifest=Metadata("https://raw.githubusercontent.com/RaheemC4/tech-tips/main/TechLoungeTweaks/release-v2.json"+freshness);
        if(!manifest.ContainsKey("distribution")||Convert.ToString(manifest["distribution"])!="installer")return "No installed-app update is available yet.";
        string latest=Convert.ToString(manifest["version"]),current=Path.GetFileName(Program.Current);
        if(!Regex.IsMatch(latest,@"^\d{4}\.\d{2}\.\d{2}\.\d{6}$"))throw new IOException("Invalid update version.");
        if(String.CompareOrdinal(latest,current)<=0){tray.Post(()=>tray.SetUpdateAvailable(false));return CurrentStatus;}
        string url=Convert.ToString(manifest["download_url"]);
        if(!url.StartsWith(Repo,StringComparison.Ordinal))throw new IOException("Unexpected release repository.");
        var files=(Dictionary<string,object>)manifest["files"];
        string expected=Convert.ToString(files["TechLoungeTweaks/TechLoungeTweaks.zip"]);
        if(!Regex.IsMatch(expected,"^[a-f0-9]{64}$"))throw new IOException("Missing update checksum.");
        // Require the independently served GitHub asset digest as well as the
        // repository manifest. Metadata races defer instead of installing.
        stage="release "+latest;
        var release=Metadata("https://api.github.com/repos/RaheemC4/tech-tips/releases/latest"+freshness);
        VerifyRelease(release,url,expected);

        string cache=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"TechLoungeTweaks","UpdateCache",Guid.NewGuid().ToString("N"));Directory.CreateDirectory(cache);
        try {
            string zip=Path.Combine(cache,"update.zip");
            string setup=Path.Combine(cache,"TechLoungeTweaks-Setup.exe");
            string staged=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "TechLoungeTweaks","Updates","pending-installer.zip");
            bool reused=false;
            stage="staged "+latest;
            if(File.Exists(staged) && new FileInfo(staged).Length<=Limit){
                // Always verify independently against BOTH published digests.
                try{VerifyAndExtract(staged,expected,setup);reused=true;}
                catch(IOException){if(File.Exists(setup))File.Delete(setup);}
            }
            if(!reused){
                stage="download "+latest;
                tray.ReportUpdate("Downloading the update…");
                using(var response=Open(url))using(var input=response.GetResponseStream())using(var output=File.Create(zip))Copy(input,output,Limit);
                stage="verify "+latest;
                tray.ReportUpdate("Verifying the installer…");
                VerifyAndExtract(zip,expected,setup);
            }
            // Never start a second installation if another updater advanced the pointer.
            if(!String.Equals(current,Path.GetFileName(Program.Current),StringComparison.Ordinal)){retry=true;return "Installed version changed. Checking again shortly.";}
            stage="install "+latest;
            if(trigger!="desktop" && trigger!="manual" && PlayWatch.Defer()){
                retry=true;
                return "Waiting for the game to finish.";
            }
            tray.ReportUpdate("Installing the update…");
            using(var install=Process.Start(new ProcessStartInfo(setup,"/S /UPDATE /D="+Program.Root){UseShellExecute=false,CreateNoWindow=true})){
                if(!install.WaitForExit(10*60*1000))return "Installer is still finishing. Check again later.";
                if(install.ExitCode!=0){stage+=" exit "+install.ExitCode;throw new IOException("Installer did not complete. Current version retained.");}
            }
            if(!String.Equals(latest,Path.GetFileName(Program.Current),StringComparison.Ordinal))
                throw new IOException("Installer did not select the expected release.");
            if(reused)try{File.Delete(staged);}catch(IOException){}catch(UnauthorizedAccessException){}
            if(tray.Exiting)return "Update installed.";
            stage="handoff "+latest;
            Program.Start(Path.Combine(Program.Root,"TechLounge.exe"),"--handoff");
            tray.HandoffStarted=true;
            return "Update installed.";
        } finally {try{Directory.Delete(cache,true);}catch(IOException){}catch(UnauthorizedAccessException){}}
    }
}
}
