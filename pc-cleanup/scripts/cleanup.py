"""pc-cleanup: see what is filling your Windows PC, clear only what is safe, and list the rest for you to decide.

  python cleanup.py scan                    # free space, safe caches (dry run), big "ask first" items, games, idle folders, RAM
  python cleanup.py safe                    # dry run: what the safe clean would remove
  python cleanup.py safe --apply            # clear re-downloadable caches only
  python cleanup.py memory                  # RAM free + the apps using most
  python cleanup.py memory --close "Notepad,Spotify"   # ask those apps to close (like clicking X; never force-kills)

Standard library only. Windows 10/11. Nothing outside the SAFE lists is ever deleted by this script.
"""
import os
import re
import shutil
import string
import subprocess
import sys
import time
from pathlib import Path

HOME = Path(os.environ.get("USERPROFILE", Path.home()))
LOCAL = Path(os.environ.get("LOCALAPPDATA", HOME / "AppData" / "Local"))
TEMP = Path(os.environ.get("TEMP", LOCAL / "Temp"))
GB = 1024 ** 3
DRIVES = [f"{d}:\\" for d in string.ascii_uppercase if os.path.exists(f"{d}:\\")]

# Re-downloadable package caches: the tool's own clean command is used.
SAFE_COMMANDS = [
    ("npm cache", ["npm", "cache", "clean", "--force"], LOCAL / "npm-cache"),
    ("pip cache", [sys.executable, "-m", "pip", "cache", "purge"], LOCAL / "pip" / "cache"),
    ("uv cache", ["uv", "cache", "clean"], LOCAL / "uv" / "cache"),
    ("pnpm store (unreferenced)", ["pnpm", "store", "prune"], LOCAL / "pnpm" / "store"),
    ("yarn cache", ["yarn", "cache", "clean"], LOCAL / "Yarn" / "Cache"),
]
# Folders whose contents are removed when NOTHING inside changed for N days. Links/junctions are never followed.
SAFE_DIRS = [
    ("Windows temp (yours)", TEMP, {"claude"}, 2),
    ("Crash dumps", LOCAL / "CrashDumps", set(), 2),
    ("npx downloads", LOCAL / "npm-cache" / "_npx", set(), 7),
    ("NVIDIA shader cache", LOCAL / "NVIDIA" / "DXCache", set(), 2),
    ("DirectX shader cache", LOCAL / "D3DSCache", set(), 2),
]
# Often huge, never touched here: reported with size so you can decide.
ASK_FIRST = [
    ("Android emulators (AVDs)", HOME / ".android"),
    ("Android SDK", LOCAL / "Android"),
    ("Docker data (WSL disk)", LOCAL / "Docker"),
    ("~/.cache (AI models, Hugging Face, Whisper)", HOME / ".cache"),
    ("Gradle cache", HOME / ".gradle"),
    ("Downloads folder", HOME / "Downloads"),
]
LAUNCHERS = {"launcher", "directxredist", "gameinputredist", "epic online services", "steamworks shared", "gamesave",
             "shaders", "content"}


def size(p: Path) -> int:
    total = 0
    for root, _dirs, files in os.walk(p, onerror=lambda e: None):
        for f in files:
            try:
                total += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                pass
    return total


def newest(p: Path) -> float:
    """Latest change of the entry or anything inside it (NTFS folder dates miss nested changes)."""
    latest = p.stat().st_mtime
    if p.is_dir():
        for root, dirs, files in os.walk(p, onerror=lambda e: None):
            for name in dirs + files:
                try:
                    latest = max(latest, os.lstat(os.path.join(root, name)).st_mtime)
                except OSError:
                    pass
    return latest


def gb(n):
    return f"{n / GB:7.1f} GB"


def ps(cmd: str) -> str:
    return subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=120).stdout


def free_space():
    print("== Free space")
    for d in DRIVES:
        try:
            u = shutil.disk_usage(d)
            print(f"  {d[0]}:  {gb(u.free)} free of {u.total / GB:.0f} GB")
        except OSError:
            pass


def steam_libraries():
    """Every Steam library, read from Steam's own libraryfolders.vdf (folder names can lie)."""
    libs = set()
    roots = [Path(d) / g for d in DRIVES for g in ("Program Files (x86)/Steam", "Steam", "SteamLibrary")]
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            roots.insert(0, Path(winreg.QueryValueEx(k, "SteamPath")[0]))  # Steam can live anywhere
    except OSError:
        pass
    for root in roots:
        vdf = root / "steamapps" / "libraryfolders.vdf"
        if vdf.exists():
            libs.add(vdf.parent)
            for m in re.finditer(r'"path"\s+"([^"]+)"', vdf.read_text(errors="ignore")):
                libs.add(Path(m.group(1).replace("\\\\", "\\")) / "steamapps")
    return [p for p in libs if (p / "common").is_dir()]


def games():
    print("\n== Installed games (ask before deleting; a launcher can reinstall them)")
    found = False
    for lib in steam_libraries():
        for g in (lib / "common").iterdir():
            if g.is_dir() and g.name.lower() not in LAUNCHERS:
                s = size(g)
                if s > 200 * 1024 ** 2:
                    found = True
                    print(f"  {gb(s)}  Steam  {g}")
    for d in DRIVES:
        for root in ("Epic Games", "Program Files/Epic Games", "XboxGames"):
            r = Path(d) / root
            if r.is_dir():
                for g in r.iterdir():
                    if g.is_dir() and g.name.lower() not in LAUNCHERS and not g.name.lower().startswith("ue_"):
                        s = size(g)
                        if s > GB:
                            found = True
                            print(f"  {gb(s)}  {g}")
    if not found:
        print("  none found")


def ask_first():
    print("\n== Ask first (big, never touched by this script)")
    for label, p in ASK_FIRST:
        if p.exists():
            print(f"  {gb(size(p))}  {label}  [{p}]")
    out = ps("Get-CimInstance Win32_PageFile | ForEach-Object { '{0}|{1}' -f $_.Name,$_.FileSize }").split()
    for line in out:
        name, sz = line.split("|")
        print(f"  {gb(int(sz))}  page file {name} (Windows setting; resizing needs a restart)")
    sysdrive = os.environ.get("SystemDrive", "C:") + "\\"
    hib = Path(sysdrive) / "hiberfil.sys"
    try:
        print(f"  {gb(os.stat(hib).st_size)}  hibernation file {hib} (`powercfg /h off` as admin removes it;"
              " also turns off Fast Startup)")
    except OSError:
        pass
    old = Path(sysdrive) / "Windows.old"
    if old.exists():
        print(f"  {gb(size(old))}  {old}: previous Windows install, rollback is lost once removed"
              " (remove it via Disk Cleanup > 'Previous Windows installation(s)')")
    print("  Recycle Bin: emptying it is permanent, so it is left to you.")
    print("  Docker build cache: `docker builder prune -f` (re-downloads, but your call).")


def idle_folders(days=60, min_gb=5):
    print(f"\n== Top-level folders over {min_gb} GB with nothing changed in {days}+ days (candidates to archive)")
    cutoff = time.time() - days * 86400
    for d in DRIVES:
        if d.upper().startswith("C"):
            continue
        for p in Path(d).iterdir():
            try:
                if not p.is_dir() or p.name.startswith(("$", "System Volume")):
                    continue
                if newest(p) < cutoff:
                    s = size(p)
                    if s > min_gb * GB:
                        print(f"  {gb(s)}  {p}")
            except OSError:
                pass


def memory():
    print("\n== Memory")
    print(ps("$os=Get-CimInstance Win32_OperatingSystem; '{0:N1} GB free of {1:N1} GB' -f ($os.FreePhysicalMemory/1MB),($os.TotalVisibleMemorySize/1MB);"
             "Get-Process | Group-Object ProcessName | ForEach-Object { '{0,7:N0} MB  {1} ({2})' -f "
             "((($_.Group|Measure-Object WorkingSet64 -Sum).Sum)/1MB), $_.Name, $_.Count } | Sort-Object -Descending | Select-Object -First 12").rstrip())
    print("  Tip: browsers are usually the biggest user. Chrome: Settings > Performance > Memory Saver puts idle tabs to sleep.")


def close_apps(names):
    for n in names:
        if not all(c.isalnum() or c in " ._-" for c in n):
            print(f"  skipped (odd characters): {n!r}")
            continue
        print(ps(f"$p = Get-Process -Name '{n}' -ErrorAction SilentlyContinue | Where-Object MainWindowHandle -ne 0;"
                 f"if(-not $p){{'  not running or no window: {n}'}} else {{ $p | ForEach-Object {{ [void]$_.CloseMainWindow() }};"
                 f"'  asked to close: {n}' }}").rstrip())


def safe(apply: bool):
    print(f"== Safe caches ({'clearing' if apply else 'dry run, add --apply to clear'})")
    before = shutil.disk_usage("C:\\").free
    for label, cmd, path in SAFE_COMMANDS:
        exe = shutil.which(cmd[0]) or (cmd[0] if os.path.isfile(cmd[0]) else None)
        s = size(path) if path.exists() else 0
        print(f"  {gb(s)}  {label}{'' if exe else ' (tool not installed)'}")
        if apply and s and exe:
            try:
                r = subprocess.run([exe] + cmd[1:], capture_output=True, text=True, timeout=600)
                if r.returncode:
                    print(f"        !  exit {r.returncode}: {(r.stderr or r.stdout).strip()[:160]}")
            except (OSError, subprocess.TimeoutExpired) as e:
                print(f"        !  {e}")
    for label, path, skip, days in SAFE_DIRS:
        if not path.exists():
            continue
        cutoff = time.time() - days * 86400
        freed = 0
        try:
            entries = list(path.iterdir())
        except OSError:
            print(f"      -    {label} (no access, skipped)")
            continue
        for e in entries:
            if e.name.lower() in skip:
                continue
            try:
                if e.is_symlink() or os.path.isjunction(e) or newest(e) > cutoff:
                    continue
                s = e.stat().st_size if e.is_file() else size(e)
                if apply:
                    shutil.rmtree(e, ignore_errors=True) if e.is_dir() else e.unlink(missing_ok=True)
                    left = (size(e) if e.is_dir() else e.stat().st_size) if e.exists() else 0
                    freed += s - left
                else:
                    freed += s
            except OSError:
                pass  # in use: leave it
        print(f"  {gb(freed)}  {label}{'' if apply else ' (would free)'}")
    if apply:
        print(f"  C: freed {(shutil.disk_usage('C:\\').free - before) / GB:.1f} GB")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "scan"
    if cmd == "scan":
        free_space()
        safe(apply=False)
        ask_first()
        games()
        idle_folders()
        memory()
    elif cmd == "safe":
        safe(apply="--apply" in sys.argv)
        free_space()
    elif cmd == "memory":
        i = sys.argv.index("--close") if "--close" in sys.argv else -1
        if 0 <= i < len(sys.argv) - 1:
            close_apps([n.strip() for n in sys.argv[i + 1].split(",") if n.strip()])
        memory()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
