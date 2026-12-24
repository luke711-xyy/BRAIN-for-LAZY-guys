#!/usr/bin/env python3
"""Build or explicitly upgrade a dedicated EventKit app without prompting for permissions."""
import argparse,datetime,os,pathlib,platform,plistlib,shutil,subprocess,sys,tempfile

APP_NAME="Second Brain Calendar Sync.app"
BUNDLE_ID="org.secondbrain.calendar-sync"
EXECUTABLE="SecondBrainCalendarSync"

def build(app,source):
    binpath=app/"Contents/MacOS"/EXECUTABLE
    binpath.parent.mkdir(parents=True,exist_ok=True)
    arch=platform.machine()
    if arch not in ("arm64","x86_64"):raise ValueError("Unsupported macOS architecture")
    # A newer Xcode can otherwise silently target a version newer than the installed OS.
    subprocess.run(["/usr/bin/xcrun","swiftc","-target",f"{arch}-apple-macos14.0",str(source),"-o",str(binpath),"-framework","EventKit","-framework","CoreGraphics"],check=True)
    info=app/"Contents/Info.plist"
    if not info.exists():
        info.write_bytes(plistlib.dumps({"CFBundleIdentifier":BUNDLE_ID,"CFBundleName":"Second Brain Calendar Sync","CFBundleDisplayName":"Second Brain Calendar Sync","CFBundleExecutable":EXECUTABLE,"CFBundlePackageType":"APPL","CFBundleShortVersionString":"1.0","CFBundleVersion":"1","NSCalendarsFullAccessUsageDescription":"Project your verified task ledger only into your dedicated iCloud calendar.","NSCalendarsUsageDescription":"Project your verified task ledger only into your dedicated iCloud calendar.","LSUIElement":True}))
    subprocess.run(["/usr/bin/codesign","--force","--sign","-",str(app)],check=True)
    subprocess.run(["/usr/bin/codesign","--verify","--strict",str(app)],check=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group();g.add_argument("--install",action="store_true");g.add_argument("--upgrade",action="store_true")
    a=p.parse_args()
    app=pathlib.Path.home()/"Applications"/APP_NAME
    source=pathlib.Path(__file__).with_name("calendar_sync.swift")
    base=pathlib.Path.home()/"Library/Application Support/SecondBrainReminders"
    if not (a.install or a.upgrade):print(f"Build only: {app}; private projection: {base}. No authorization or calendar writes.");return
    if sys.platform!="darwin":p.error("EventKit is macOS only")
    if a.install and app.exists():p.error("App already exists; use owner-approved --upgrade")
    if a.upgrade:
        if not app.is_dir() or app.is_symlink():p.error("Existing app required")
        info=plistlib.loads((app/"Contents/Info.plist").read_bytes())
        if info.get("CFBundleIdentifier")!=BUNDLE_ID or info.get("CFBundleExecutable")!=EXECUTABLE:p.error("Wrong app identity; stop")
        if subprocess.run(["/usr/bin/pgrep","-x",EXECUTABLE],capture_output=True).returncode==0:p.error("Calendar sync is running; wait and retry")
        target=f"gui/{os.getuid()}/org.secondbrain.reminders.calendar"
        if subprocess.run(["/bin/launchctl","print",target],capture_output=True).returncode==0:p.error("Disable the calendar refresh agent before upgrading")
    base.mkdir(mode=0o700,parents=True,exist_ok=True)
    app.parent.mkdir(parents=True,exist_ok=True)
    # Build and verify a staged bundle before replacing the actual app.
    with tempfile.TemporaryDirectory(dir=app.parent,prefix=".second-brain-calendar-build-") as td:
        stage=pathlib.Path(td)/APP_NAME
        if a.upgrade:shutil.copytree(app,stage)
        build(stage,source)
        if a.upgrade:
            backup=base/("calendar-app-backup-"+datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
            backup.mkdir(mode=0o700)
            shutil.copytree(app,backup/APP_NAME)
            old=pathlib.Path(td)/"previous.app"
            app.rename(old)
            try:stage.rename(app)
            except OSError:old.rename(app);raise
        else:stage.rename(app)
    print("Built. For upgrade: regenerate the latest note-bearing projection with a new ledger revision, then owner explicitly opens --authorize if macOS asks again. Verify note readback before re-enabling refresh. No calendar or permission changed by installer.")
if __name__=="__main__":main()
