---
name: pc-cleanup
description: Free disk space and memory on a Windows PC safely - measure what is filling C:, D:, E:, clear only re-downloadable caches by itself, move photos and videos to cloud storage with a hash check before any local delete, and list everything else (games, Docker, Android emulators, AI models, page file, old folders) for the user to decide. Use when the user says "free up space", "clean my PC", "my C drive is full", "not enough space to install", "delete unnecessary files", "free up RAM", "PC is slow", "remove my games", or "back up my photos and videos to the cloud and delete them".
---

# pc-cleanup

One script measures, clears only what is safe, and hands you a list for everything else.
`S=<this skill folder>/scripts/cleanup.py` (Python 3.12+, standard library only, Windows 10/11)

```bash
python $S scan                 # free space, safe caches (dry run), ask-first items, games, idle folders, RAM
python $S safe --apply         # clear re-downloadable caches: npm, pip, uv, yarn, pnpm prune; temp, crash dumps, shader
                               # caches and npx downloads with nothing inside changed for 2 days (npx: 7)
python $S memory               # RAM free + the apps using the most
python $S memory --close "Spotify,Notepad"   # ask named apps to close (like clicking X, never force-kill)
```

## The order, every time

1. `scan`. Read all of it before touching anything.
2. `safe --apply`. No question needed: each tool re-downloads what it needs.
3. Photos and videos: offer the cloud move (next section). Ask once which folders and which remote.
4. Everything under **Ask first** and **Installed games**: show it with sizes, let the user pick, delete only what they named.
5. Report per drive: free space before and after, what went, what is waiting on them.

## Photos and videos to the cloud

```bash
python scripts/offload.py "D:\Videos" gdrive:PC-archive/Videos            # dry run
python scripts/offload.py "D:\Videos" gdrive:PC-archive/Videos --apply    # copy, verify by hash, delete verified only
```

Needs [rclone](https://rclone.org) with a remote set up once (`rclone config`). It keeps the folder layout, skips anything
changed in the last 3 days (work in progress), deletes a local file only when the cloud copy's hash matches and the file
did not change meanwhile, and logs every deletion to `offload-log.tsv`. Run it detached for big folders; it resumes.
Google Drive creates only about one file per second, so thousands of small images (render frames) are faster zipped first.

## Rules learned the hard way

- **Folder names lie.** A folder called "Red Dead Redemption 2" held a Steam library with two other games. Look inside
  before deleting anything; the scan reads Steam's own `libraryfolders.vdf` to find libraries.
- **Delete a Steam game properly:** close Steam, remove `steamapps\common\<game>` and its `appmanifest_<id>.acf`, then
  delete the dead Start menu / desktop shortcuts. Or uninstall it from the launcher.
- **Never delete without a yes:** Docker data, Android SDK/emulators, `~\.cache` (AI models), the Recycle Bin (permanent),
  the page file (resizing needs a restart), the hibernation file (`powercfg /h off` also kills Fast Startup),
  `C:\Windows.old` (removing it loses the rollback to the previous Windows), anything in a Claude/agent temp folder (a live session may be using it).
- **Leave `C:\Windows\SoftwareDistribution\Download` alone**: clearing it mid-update can break a pending update.
  Disk Cleanup's "Windows Update Cleanup" is the safe way.
- **Memory:** the browser is usually the hog. Chrome's Memory Saver (Settings > Performance) puts idle tabs to sleep.
  Close only apps the user names, and say so first if one could have unsaved work.
- Windows may refuse to remove a top-level drive folder in one go: empty it, then remove the empty folder.
- "Access is denied" on delete usually means a read-only file or a program holding it open (System Informer shows which).

## Best open-source helpers (checked on GitHub, Dec 2026; install only with the user's yes)

| need | tool | command | install |
|---|---|---|---|
| Windows' own junk | Disk Cleanup | `cleanmgr /sageset:1` once, then `cleanmgr /sagerun:1`; `Dism /Online /Cleanup-Image /StartComponentCleanup` (admin, never `/ResetBase`) | built in |
| temp, logs, browser caches | [BleachBit](https://github.com/bleachbit/bleachbit) | `bleachbit_console.exe --preview system.tmp system.logs chrome.cache`, then `--clean` (never cookies, passwords, history, `--overwrite`) | `winget install BleachBit.BleachBit` |
| old node_modules | [npkill](https://github.com/voidcosmos/npkill) | report: `npx npkill -d D:\ --json --older-than 90`; delete only with a yes | npx |
| build leftovers (target, gradle, Unity) | [kondo](https://github.com/tbillington/kondo) | `kondo --older 3M D:\ E:\` | `winget install tbillington.kondo` |
| big files, duplicates, empty folders | [Czkawka](https://github.com/qarmin/czkawka) | `czkawka_cli big -d C:\Users -n 50 -f big.txt` (report only, never `-D`) | `winget install qarmin.czkawka.cli` |
| what is taking the space | [dust](https://github.com/bootandy/dust) / [gdu](https://github.com/dundee/gdu) | `dust -d 2 -n 40 C:\` | `winget install bootandy.dust` |
| same, as a picture | [WinDirStat](https://github.com/windirstat/windirstat) (open source) or WizTree (free, not open source, reads the MFT so it scans in seconds) | GUI treemap; look only, delete from Explorer | `winget install WinDirStat.WinDirStat` / `winget install AntibodySoftware.WizTree` |
| keep it clean afterwards | Storage Sense | Settings > System > Storage > Storage Sense: temp files on, Recycle Bin after 30 days only if the user agrees | built in |
| old driver packages (often 5-20 GB) | [DriverStore Explorer](https://github.com/lostindark/DriverStoreExplorer) | GUI: remove only old versions, never the driver in use | GitHub release |
| shrink folders without deleting | [CompactGUI](https://github.com/IridiumIO/CompactGUI) or `compact /c /s /exe:lzx <dir>` | for static folders (apps, SDKs, old projects) | built in / GitHub release |
| who is locking a file | [System Informer](https://github.com/winsiderss/systeminformer) | find the handle behind "Access is denied" | GitHub release |
| RAM standby list | [WinMemoryCleaner](https://github.com/IgorMundstein/WinMemoryCleaner) | `WinMemoryCleaner.exe /StandbyList /ModifiedPageList /CombinedPageList` (small gain) | `winget install IgorMundstein.WinMemoryCleaner` |

Never run unattended: Win11Debloat, Chris Titus winutil (they remove system apps and change settings), Bulk Crap
Uninstaller, `docker system prune -a --volumes`, WSL `--set-sparse`, VHDX compaction (needs `wsl --shutdown`), page-file changes.

## Files

```
pc-cleanup/
  SKILL.md
  scripts/cleanup.py   scan | safe [--apply] | memory [--close "A,B"]
  scripts/offload.py   <folder> <remote:path> [--apply] [--min-age-days N]
```
