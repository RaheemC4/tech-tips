using System;
using System.Diagnostics.Eventing.Reader;
using System.Globalization;

namespace TechLounge {
// Keep the last confirmed creation separate from the most recent attempt.
sealed class RestoreHistory {
    const string Key="LastRestorePointUtc";
    readonly bool persist;
    DateTime? savedUtc;
    internal bool Checking,Unavailable;
    internal bool HasSave {get{return savedUtc.HasValue;}}
    internal string Summary {
        get {
            if(!HasSave)return Checking?"Checking…":Unavailable?"Unavailable":"No record";
            var local=savedUtc.Value.ToLocalTime();
            var today=DateTime.Today;
            string format=local.Date==today?"hh:mm tt":local.Year==today.Year?"d MMM":"d MMM yyyy";
            return local.ToString(format,CultureInfo.InvariantCulture);
        }
    }
    internal string Caption {
        get {
            if(!HasSave)return "Save your current settings";
            return "Last saved "+savedUtc.Value.ToLocalTime().ToString("d MMM yyyy 'at' hh:mm tt",CultureInfo.InvariantCulture);
        }
    }

    internal RestoreHistory(bool persist){
        this.persist=persist;
        if(!persist)return;
        DateTime value;
        if(DateTime.TryParseExact(Program.Setting(Key,""),"o",CultureInfo.InvariantCulture,
            DateTimeStyles.RoundtripKind,out value) && Valid(value))savedUtc=value;
    }

    static bool Valid(DateTime value){
        return value.Kind==DateTimeKind.Utc && value.Year>=2000 && value<=DateTime.UtcNow;
    }
    internal void Remember(DateTime utc){
        // A background lookup may finish after the user saves a newer point.
        if(!Valid(utc)||savedUtc>=utc)return;
        savedUtc=utc;
        if(!persist)return;
        try{Program.Save(Key,utc.ToString("o",CultureInfo.InvariantCulture));}
        catch(UnauthorizedAccessException){}
        catch(System.Security.SecurityException){}
        catch(System.IO.IOException){}
    }

    internal static DateTime? LatestEventUtc(){
        // 8194 records successful creation. Match the description field exactly,
        // independent of the display language or the creating process's path.
        const string filter="*[System[Provider[@Name='System Restore'] and EventID=8194] and EventData[Data[2]='TechLoungeTweaks']]";
        var query=new EventLogQuery("Application",PathType.LogName,filter){ReverseDirection=true};
        using(var reader=new EventLogReader(query){BatchSize=1})
        using(var entry=reader.ReadEvent()){
            return entry==null||!entry.TimeCreated.HasValue?(DateTime?)null:entry.TimeCreated.Value.ToUniversalTime();
        }
    }
}
}
