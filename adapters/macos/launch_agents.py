"""Optional calendar and Atoll refresh agents for macOS. No permission prompt on startup."""
import argparse,os,plistlib,subprocess,sys
from pathlib import Path
def main():
    p=argparse.ArgumentParser();p.add_argument("adapter",choices=["calendar","atoll"]);p.add_argument("action",choices=["preview","enable","disable"]);a=p.parse_args()
    label="org.secondbrain.reminders."+a.adapter
    base=Path.home()/"Library/Application Support/SecondBrainReminders"
    path=Path.home()/"Library/LaunchAgents"/(label+".plist")
    d={"Label":label,"ProgramArguments":[sys.executable,str(Path(__file__).with_name("refresh_"+a.adapter+".py"))],"RunAtLoad":True,"StartInterval":60,"ProcessType":"Background","EnvironmentVariables":{"SECOND_BRAIN_REMINDER_HOME":str(base)}}
    if os.getenv("SECOND_BRAIN_NODE"):d["EnvironmentVariables"]["SECOND_BRAIN_NODE"]=os.environ["SECOND_BRAIN_NODE"]
    if os.getenv("SECOND_BRAIN_TIMEZONE"):d["EnvironmentVariables"]["SECOND_BRAIN_TIMEZONE"]=os.environ["SECOND_BRAIN_TIMEZONE"]
    data=plistlib.dumps(d)
    if a.action=="preview":print(data.decode());return
    if sys.platform!="darwin":p.error("macOS only")
    domain=f"gui/{os.getuid()}";target=domain+"/"+label
    if a.action=="disable":
        subprocess.run(["launchctl","bootout",target],capture_output=True);subprocess.run(["launchctl","disable",target],check=True);return
    if a.adapter=="calendar" and not (base/"calendar-status.json").is_file():p.error("Authorize and verify Calendar sync first")
    if a.adapter=="atoll" and not (base/"agenda.json").is_file():p.error("Create verified agenda and authorize Atoll first")
    if path.exists() and path.read_bytes()!=data:p.error("Existing job differs; review before upgrading")
    path.parent.mkdir(exist_ok=True);path.write_bytes(data);path.chmod(0o600)
    subprocess.run(["launchctl","enable",target],check=True)
    if subprocess.run(["launchctl","print",target],capture_output=True).returncode:subprocess.run(["launchctl","bootstrap",domain,str(path)],check=True)
    else:subprocess.run(["launchctl","kickstart","-k",target],check=True)
if __name__=="__main__":main()
