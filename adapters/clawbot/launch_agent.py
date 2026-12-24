#!/usr/bin/env python3
"""Print or install a user-authorized launchd agent; never silently enable."""
import argparse,os,plistlib,sys,subprocess
from pathlib import Path
from bridge import BASE,CRED
from wake_listener import CFG,load
LABEL="org.secondbrain.clawbot-wake"
def spec():
    return {"Label":LABEL,"ProgramArguments":[sys.executable,str(Path(__file__).with_name("official_listener.py"))],"EnvironmentVariables":{"SECOND_BRAIN_CLAWBOT_HOME":str(BASE)},"RunAtLoad":True,"KeepAlive":{"SuccessfulExit":False},"ThrottleInterval":20,"ProcessType":"Background"}
def main():
    p=argparse.ArgumentParser();p.add_argument("action",choices=["preview","enable","disable"]);a=p.parse_args()
    content=plistlib.dumps(spec())
    if a.action=="preview":print(content.decode());return
    if sys.platform!="darwin":p.error("launchd is only available on macOS")
    domain=f"gui/{os.getuid()}";target=domain+"/"+LABEL
    path=Path.home()/"Library/LaunchAgents"/(LABEL+".plist")
    if a.action=="disable":
        subprocess.run(["launchctl","bootout",target],capture_output=True)
        subprocess.run(["launchctl","disable",target],check=True);return
    c=load(CFG,{})
    if not CRED.exists() or c.get("enabled") is not True:p.error("Bind and verify the signed wake and owner event first")
    if path.exists() and path.read_bytes()!=content:p.error("Existing agent differs; review before changing")
    path.parent.mkdir(exist_ok=True);path.write_bytes(content);path.chmod(0o600)
    subprocess.run(["launchctl","enable",target],check=True)
    if subprocess.run(["launchctl","print",target],capture_output=True).returncode:
        subprocess.run(["launchctl","bootstrap",domain,str(path)],check=True)
    else:subprocess.run(["launchctl","kickstart","-k",target],check=True)
if __name__=="__main__":main()
