using Microsoft.Win32;
using System;
using System.Collections.Generic;
using System.IO;
using System.Net;
using System.Reflection;
using System.Text;
using System.Text.RegularExpressions;

namespace TechLounge {
static class DriverFeed {
    static readonly string[][] lookups=ReadLookups();
    static string[][] ReadLookups(){
        using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("NvidiaLookups"))
        using(var reader=new StreamReader(stream))return Program.Json.Deserialize<string[][]>(reader.ReadToEnd());
    }
    internal static string Lookup(string name){
        var amd=RadeonFeed.Lookup(name);
        if(amd!=null)return amd;
        // The interactive tool can offer a support page for unknown models.
        // Automatic notifications need a matching desktop Game Ready lookup.
        if(!Regex.IsMatch(name,@"^NVIDIA GeForce ",RegexOptions.IgnoreCase)||
           Regex.IsMatch(name,@"Laptop|Mobile|Max-Q",RegexOptions.IgnoreCase))return null;
        foreach(var row in lookups)if(Regex.IsMatch(name,row[0],RegexOptions.IgnoreCase))return row[1];
        return null;
    }
    internal static int Number(string version){
        if(!Regex.IsMatch(version??"",@"^[0-9]{3,4}\.[0-9]{2}$"))return 0;
        return int.Parse(version.Replace(".",""));
    }
    internal static int InstalledNumber(string version){
        if(!Regex.IsMatch(version??"",@"^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]{4}$"))return 0;
        string digits=version.Replace(".","");
        return int.Parse(digits.Substring(digits.Length-5));
    }
    internal static Dictionary<string,int> Adapters(){
        // Read the currently mapped adapters, not old driver packages. Multiple
        // display outputs on one card map to the same driver.
        var cards=new Dictionary<string,int>(StringComparer.OrdinalIgnoreCase);
        const string prefix=@"\Registry\Machine\System\CurrentControlSet\Control\Video\";
        using(var video=Registry.LocalMachine.OpenSubKey(@"HARDWARE\DEVICEMAP\VIDEO")){
            if(video==null)return cards;
            foreach(string entry in video.GetValueNames()){
                if(!entry.StartsWith(@"\Device\Video",StringComparison.OrdinalIgnoreCase))continue;
                string path=video.GetValue(entry) as string;
                if(path==null||!path.StartsWith(prefix,StringComparison.OrdinalIgnoreCase))continue;
                using(var adapter=Registry.LocalMachine.OpenSubKey(path.Substring(@"\Registry\Machine\".Length))){
                    if(adapter==null)continue;
                    string name=Convert.ToString(adapter.GetValue("DriverDesc")).Trim();
                    if(cards.ContainsKey(name)||Lookup(name)==null)continue;
                    // The Windows display driver number and Adrenalin package use unrelated versions.
                    int installed=RadeonFeed.Lookup(name)!=null
                        ?RadeonFeed.Number(adapter.GetValue("RadeonSoftwareVersion") as string)
                        :InstalledNumber(adapter.GetValue("DriverVersion") as string);
                    cards.Add(name,installed);
                }
            }
        }
        return cards;
    }

    static HttpWebRequest Request(string url){
        ServicePointManager.SecurityProtocol=SecurityProtocolType.Tls12;
        var req=(HttpWebRequest)WebRequest.Create(url);
        req.UserAgent="Mozilla/5.0 TechLoungeTweaks/1.0";
        req.AllowAutoRedirect=false;
        req.AutomaticDecompression=DecompressionMethods.GZip|DecompressionMethods.Deflate;
        req.Timeout=10000;req.ReadWriteTimeout=10000;
        return req;
    }
    internal static string Latest(string json,out string download){
        string newest=null;download=null;
        var data=Program.Json.Deserialize<Dictionary<string,object>>(json);
        foreach(var raw in (System.Collections.IEnumerable)data["IDS"]){
            var entry=(Dictionary<string,object>)raw;
            var info=(Dictionary<string,object>)entry["downloadInfo"];
            string version=Convert.ToString(info["Version"]).Trim();
            string link=Convert.ToString(info["DownloadURL"]).Trim();
            if(Number(version)>Number(newest) && DriverLinks.IsOfficial(link,"NVIDIA")
                && Regex.IsMatch(new Uri(link).AbsolutePath,@"^/Windows/"+Regex.Escape(version)+@"/[A-Za-z0-9_.()-]+\.exe$",RegexOptions.IgnoreCase)){
                newest=version;download=link;
            }
        }
        if(newest==null)throw new InvalidDataException("No verified Game Ready link.");
        return newest;
    }
    internal static string Check(string url,out string download){
        using(var response=(HttpWebResponse)Request(url).GetResponse()){
            if(response.StatusCode!=HttpStatusCode.OK)throw new IOException("Driver lookup unavailable.");
            using(var reader=new StreamReader(response.GetResponseStream())){
                var buffer=new char[4096];var body=new StringBuilder();
                int n;
                while((n=reader.Read(buffer,0,buffer.Length))>0){
                    if(body.Length+n>512*1024)throw new InvalidDataException("Driver lookup too large.");
                    body.Append(buffer,0,n);
                }
                if(url.StartsWith(RadeonFeed.Prefix,StringComparison.Ordinal)){
                    download=null; // The action opens the verified product page, never an extracted executable.
                    return RadeonFeed.Latest(url,body.ToString());
                }
                return Latest(body.ToString(),out download);
            }
        }
    }
    internal static bool Published(string download){
        var request=Request(download);
        request.Method="HEAD";
        using(var response=(HttpWebResponse)request.GetResponse())
            return response.StatusCode==HttpStatusCode.OK && response.ContentLength>0;
    }
}
}
