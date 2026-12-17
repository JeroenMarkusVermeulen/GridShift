"""Locate an Epic installation and build the editor target, then launch GridShift."""
from pathlib import Path
import json
import os
import subprocess
import sys
import time
import urllib.request
import webbrowser
import socket
import hashlib

BASE = Path(__file__).resolve().parent
PROJECT = BASE / "game/GridShift.uproject"
EDITOR = "Engine/Binaries/Win64/UnrealEditor.exe"
BUILD = "Engine/Build/BatchFiles/Build.bat"
URL = "http://127.0.0.1:8741/"
VERSION = json.loads(PROJECT.read_text(encoding="utf-8-sig"))["EngineAssociation"]

def matches_engine(root):
    if not (root/EDITOR).is_file() or not (root/BUILD).is_file():
        return False
    try:
        info = json.loads((root/"Engine/Build/Build.version").read_text(encoding="utf-8-sig"))
        return f"{info['MajorVersion']}.{info['MinorVersion']}" == VERSION
    except (OSError, ValueError, KeyError, TypeError):
        return False

def find_engine():
    if os.getenv("GRID_UE"):
        root = Path(os.environ["GRID_UE"].strip('"'))
        if matches_engine(root):
            return root
        print(f"GRID_UE wijst niet naar Unreal Engine {VERSION}. Ik zoek verder.")
    roots = []
    manifest = Path(os.environ.get("ProgramData",r"C:\ProgramData")) / "Epic/UnrealEngineLauncher/LauncherInstalled.dat"
    if manifest.exists():
        try:
            items = json.loads(manifest.read_text(encoding="utf-8-sig")).get("InstallationList", [])
            roots.extend(Path(item["InstallLocation"]) for item in items
                         if item.get("AppName") == "UE_" + VERSION and item.get("InstallLocation"))
        except (OSError, ValueError, AttributeError, TypeError):
            pass
    for drive in ("C:/","D:/","E:/"):
        for folder in ("Program Files/Epic Games","Epic Games","Unreal Engine",""):
            roots.append(Path(drive)/folder/("UE_" + VERSION))
    return next((r for r in roots if matches_engine(r)), None)

def online():
    try:
        with urllib.request.urlopen(URL+"api/field",timeout=1) as response:
            return json.load(response).get("sector")==7
    except (OSError,ValueError):
        return False

def main():
    root = find_engine()
    if "--check" in sys.argv:
        print("Unreal:",root,"Project:",PROJECT.is_file(),"Server:",online())
        return 0 if root and PROJECT.is_file() else 1
    if not root:
        print(f"Geen volledige Unreal Engine {VERSION}-installatie gevonden.")
        root=Path(input(f"Plak de map van de engine, bijvoorbeeld D:\\Unreal Engine\\UE_{VERSION}: ").strip().strip('"'))
    if not matches_engine(root):
        print(f"Kies de map van Unreal Engine {VERSION} waarin de submap Engine staat.")
        return 1
    mesh = PROJECT.parent / "Content/Sector07/Hall.gsmesh"
    expected = json.loads((BASE/"tools/sector07.json").read_text(encoding="utf-8-sig"))
    if not mesh.exists() or hashlib.sha256(mesh.read_bytes()).hexdigest()!=expected["binarySha256"]:
        print("De Blender-kamer ontbreekt of is beschadigd. Pak de volledige projectmap uit.")
        return 1
    print("GridShift / Sector 07    -    Blender-model gecontroleerd.",flush=True)
    print("Bouwen met",root,flush=True)
    result=subprocess.run([str(root/BUILD),"GridShiftEditor","Win64","Development",
                           "-Project="+str(PROJECT),"-WaitMutex","-NoHotReloadFromIDE"])
    if result.returncode:
        print("Build mislukt. Controleer de eerste foutmelding hierboven.")
        print("Bouwlog:", Path(os.environ.get("LOCALAPPDATA", "")) / "UnrealBuildTool/Log.txt")
        return 1
    if "--build-only" in sys.argv:
        return 0
    editor_mode="--editor" in sys.argv
    mat=PROJECT.parent/"Content/Grid/M_Sector07.uasset"
    if not editor_mode and not mat.is_file():
        print("Eerste start: Unreal maakt de materialen voor de schakelhal...",flush=True)
        cmd=root/"Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
        if cmd.exists():
            subprocess.run([str(cmd),str(PROJECT),"-run=pythonscript",
                            "-script="+str(PROJECT.parent/"Content/Python/init_unreal.py"),
                            "-AllowCommandletRendering","-NoSound","-Unattended","-NoP4","-NoSplash",
                            "-abslog="+str(PROJECT.parent/"Saved/Logs/SectorMaterial.log")],
                           cwd=PROJECT.parent)
        if not mat.is_file():
            print("Het reservemateriaal wordt gebruikt. Zie Saved/Logs/SectorMaterial.log.")
    return play(root, editor_mode)

def play(root, editor_mode):
    global URL
    port=8741
    service=None
    log=PROJECT.parent/"Saved/Logs"
    log.mkdir(exist_ok=True,parents=True)
    if not online():
        with socket.socket() as test:
            try: test.bind(("127.0.0.1",port))
            except OSError:
                # Leave unrelated programs or an older instance running.
                test.bind(("127.0.0.1",0))
                port=test.getsockname()[1]
                URL=f"http://127.0.0.1:{port}/"
        with (log/"Meldkamer.log").open("w",encoding="utf-8") as dest:
            service=subprocess.Popen([sys.executable,str(BASE/"server.py")],cwd=BASE,
                    env=dict(os.environ,GRID_PORT=str(port)),stdout=dest,stderr=subprocess.STDOUT,
                    creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        for _ in range(60):
            if online(): break
            if service and service.poll() is not None: break
            time.sleep(.25)
        if not online():
            print("De meldkamer kon niet starten. Controleer game/Saved/Logs/Meldkamer.log.")
            print("Installeer zo nodig de Python-pakketten met python -m pip install -r requirements.txt")
            return 1
        print("Meldkamer:",URL,flush=True)
        print("Laat dit venster open. Druk in de game op Enter voor solo of start een teamronde in de browser.",flush=True)
        webbrowser.open(URL)
        args=[str(root/EDITOR),str(PROJECT),f"-GridPort={port}","-NoSplash"]
        if not editor_mode:
            args.extend(["-game","-windowed","-ResX=1280","-ResY=720"])
        return subprocess.run(args,cwd=PROJECT.parent).returncode
    finally:
        if service and service.poll() is None:
            service.terminate()
            service.wait(timeout=6)

if __name__=="__main__":
    sys.exit(main())
