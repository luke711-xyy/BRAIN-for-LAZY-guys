import Foundation
import EventKit
import CoreGraphics

let base=ProcessInfo.processInfo.environment["SECOND_BRAIN_REMINDER_HOME"].map{URL(fileURLWithPath:$0)} ?? FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/SecondBrainReminders")
let config=base.appendingPathComponent("calendar-binding.json")
let projection=base.appendingPathComponent("calendar-agenda.json")
let statusFile=base.appendingPathComponent("calendar-status.json")
func writeJSON<T: Encodable>(_ v:T,_ path:URL)throws {
    let d=try JSONEncoder().encode(v);try d.write(to:path,options:.atomic);try FileManager.default.setAttributes([.posixPermissions:0o600],ofItemAtPath:path.path)
}
struct Task: Codable { let id:String;let title:String;let due:String?;let status:String;let note:String }
struct Projection: Codable { let revision:Int;let tasks:[Task] }
struct Binding: Codable { let calendarID:String; var events:[String:String]; var revision:Int }
struct Status: Codable { let status:String; let detail:String; let revision:Int?;let count:Int? }
func report(_ s:String,_ detail:String,_ rev:Int?=nil,_ count:Int?=nil) {try? writeJSON(Status(status:s,detail:detail,revision:rev,count:count),statusFile);print("\(s): \(detail)")}
func load<T:Decodable>(_ t:T.Type,_ p:URL)throws->T{try JSONDecoder().decode(t,from:Data(contentsOf:p))}
enum SyncError:Error{case invalidProjection,iCloudCalendarUnavailable,bindingMismatch,calendarNameExists}
let store=EKEventStore()
let title="Second Brain 日程"
let formatter=ISO8601DateFormatter()
let formatterFractional:ISO8601DateFormatter={let f=ISO8601DateFormatter();f.formatOptions=[.withInternetDateTime,.withFractionalSeconds];return f}()
func parseDate(_ s:String)->Date?{formatter.date(from:s) ?? formatterFractional.date(from:s)}
func marker(_ id:String)->URL? {guard id.range(of:"^[A-Za-z0-9._:-]{1,120}$",options:.regularExpression) != nil else{return nil};return URL(string:"second-brain-reminder://task/"+id)}
func eventNotes(_ task:Task)->String {
    let base="Dot 日程（时间标记，提醒由助手发送）"
    return task.note.isEmpty ? base : task.note+"\n\n"+base
}
func run()throws{
    let d=try load(Projection.self,projection)
    let filtered=d.tasks.filter{$0.status=="todo" && $0.due != nil}
    var desired=[String:(Task,Date,URL)]()
    for t in filtered {guard let ds=t.due,let date=parseDate(ds),let u=marker(t.id),!t.title.isEmpty,t.title.count<=1000,t.note.count<=4000,desired[t.id]==nil else{throw SyncError.invalidProjection};desired[t.id]=(t,date,u)}
    var binding:Binding
    let cal:EKCalendar
    if FileManager.default.fileExists(atPath:config.path){
        binding=try load(Binding.self,config)
        guard d.revision>=binding.revision,let c=store.calendar(withIdentifier:binding.calendarID),c.source.sourceType == .calDAV,c.source.title.caseInsensitiveCompare("iCloud") == .orderedSame,c.allowsContentModifications,c.title==title else{throw SyncError.bindingMismatch}
        cal=c
    } else {
        // User explicitly approved a dedicated calendar in the existing personal iCloud account.
        let sources=store.sources.filter{$0.sourceType == .calDAV && $0.title.caseInsensitiveCompare("iCloud") == .orderedSame}
        guard sources.count==1,let icloud=sources.first else{throw SyncError.iCloudCalendarUnavailable}
        guard !store.calendars(for:.event).contains(where:{$0.title==title && $0.source.sourceIdentifier==icloud.sourceIdentifier}) else{throw SyncError.calendarNameExists}
        let c=EKCalendar(for:.event,eventStore:store);c.title=title;c.source=icloud;c.cgColor=CGColor(red:0.29,green:0.64,blue:0.99,alpha:1)
        try store.saveCalendar(c,commit:true);cal=c;binding=Binding(calendarID:c.calendarIdentifier,events:[:],revision:-1);try writeJSON(binding,config)
    }
    // Only our own marked events in the bound local calendar. Recover from interrupted writes
    // by looking within the exact desired start window before creating any new event.
    var mapping=binding.events
    for (id,row) in desired {
        let (task,date,url)=row
        var event:EKEvent?=nil
        if let old=mapping[id],let e=store.event(withIdentifier:old),e.calendar.calendarIdentifier==cal.calendarIdentifier,e.url==url {event=e}
        if event==nil{
            let predicate=store.predicateForEvents(withStart:date.addingTimeInterval(-360),end:date.addingTimeInterval(360),calendars:[cal])
            let matches=store.events(matching:predicate).filter{$0.url==url}
            if matches.count>1{throw SyncError.bindingMismatch}
            event=matches.first
        }
        let e=event ?? EKEvent(eventStore:store)
        let end=date.addingTimeInterval(60)
        if event==nil || e.title != task.title || e.startDate != date || e.endDate != end || e.hasAlarms || e.url != url || e.notes != eventNotes(task) {
            e.calendar=cal;e.title=task.title;e.startDate=date;e.endDate=end;e.isAllDay=false;e.url=url;e.alarms=[];e.notes=eventNotes(task)
            try store.save(e,span:.thisEvent,commit:true)
        }
        guard let eid=e.eventIdentifier else{throw SyncError.bindingMismatch}
        mapping[id]=eid
        // Checkpoint after each addition so crash/retry never duplicates.
        binding.events=mapping;try writeJSON(binding,config)
    }
    for (id,eid) in mapping where desired[id]==nil {
        if let e=store.event(withIdentifier:eid),e.calendar.calendarIdentifier==cal.calendarIdentifier,e.url==marker(id){try store.remove(e,span:.thisEvent,commit:true)}
        mapping.removeValue(forKey:id)
    }
    binding.events=mapping;binding.revision=d.revision;try writeJSON(binding,config)
    // Read back the exact managed events, not other calendar data.
    var found=0
    for (id,row) in desired {guard let eid=mapping[id],let e=store.event(withIdentifier:eid),e.calendar.calendarIdentifier==cal.calendarIdentifier,e.url==row.2,e.title==row.0.title,e.startDate==row.1,e.notes==eventNotes(row.0) else{throw SyncError.bindingMismatch};found+=1}
    report("synced","iCloud calendar and task notes verified",d.revision,found)
}
let auth=EKEventStore.authorizationStatus(for:.event)
if auth == .fullAccess || auth == .authorized {
    do {try run()}catch{report("error",String(describing:error));exit(1)}
} else if CommandLine.arguments.contains("--authorize") && auth == .notDetermined {
    let group=DispatchGroup();group.enter()
    var allowed=false
    store.requestFullAccessToEvents{granted,_ in allowed=granted;group.leave()}
    while group.wait(timeout:.now()) != .success {RunLoop.current.run(until:Date(timeIntervalSinceNow:0.1))}
    if allowed {do{try run()}catch{report("error",String(describing:error));exit(1)}}else{report("permission_required","calendar access not approved");exit(2)}
} else {report("permission_required","approve Calendar full access for Second Brain Calendar Sync");exit(2)}
