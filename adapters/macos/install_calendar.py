#!/usr/bin/env python3
"""Build a dedicated local EventKit app. Explicit owner action; no calendar permission prompt."""
import argparse,os,pathlib,plistlib,subprocess,sys
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--install",action="store_true");a=p.parse_args()
    app=pathlib.Path.home()/"Applications/Second Brain Calendar Sync.app"
    source=pathlib.Path(__file__).with_name("calendar_sync.swift")
    base=pathlib.Path.home()/"Library/Application Support/SecondBrainReminders"
    if not a.install:print(f"Build only: {app}; private projection: {base}. No authorization or calendar writes.");return
    if sys.platform!="darwin":p.error("EventKit is macOS only")
    if app.exists():p.error("App already exists; review and keep existing permission before upgrading")
    base.mkdir(mode=0o700,parents=True,exist_ok=True)
    binpath=app/"Contents/MacOS/SecondBrainCalendarSync"
    binpath.parent.mkdir(parents=True)
    subprocess.run(["/usr/bin/xcrun","swiftc",str(source),"-o",str(binpath),"-framework","EventKit","-framework","CoreGraphics"],check=True)
    info={"CFBundleIdentifier":"org.secondbrain.calendar-sync","CFBundleName":"Second Brain Calendar Sync","CFBundleDisplayName":"Second Brain Calendar Sync","CFBundleExecutable":"SecondBrainCalendarSync","CFBundlePackageType":"APPL","CFBundleShortVersionString":"1.0","NSCalendarsFullAccessUsageDescription":"Project your verified task ledger only into your dedicated iCloud calendar.","NSCalendarsUsageDescription":"Project your verified task ledger only into your dedicated iCloud calendar.","LSUIElement":True}
    (app/"Contents/Info.plist").write_bytes(plistlib.dumps(info))
    subprocess.run(["/usr/bin/codesign","--force","--sign","-",str(app)],check=True)
    print("Built; owner explicitly runs --authorize only after setting a valid projection. No calendar created yet.")
if __name__=="__main__":main()
