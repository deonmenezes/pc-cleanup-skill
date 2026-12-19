# pc-cleanup: a Claude Code skill that frees up your PC without wrecking it

My C: drive had 2.9 GB left. I told Claude "free up space". It found over 500 GB, backed my photos and videos up to
Google Drive, checked every file before deleting it, and asked me before touching anything big.

This is that skill, cleaned up for anyone to use.

## What it does

- **Scans** every drive: free space, caches, games, Docker, Android emulators, AI models, old untouched folders, RAM hogs.
- **Clears only safe stuff by itself**: package caches (npm, pip, uv, yarn, pnpm) and old temp/shader/crash files that tools re-create.
- **Moves photos and videos to the cloud** with [rclone](https://rclone.org), and deletes a local file only after the
  cloud copy's hash matches.
- **Asks you** before anything big: games, Docker, emulators, AI models, the Recycle Bin, the page file.
- Lists the best open-source cleanup tools from GitHub (BleachBit, Czkawka, npkill, kondo, dust, WinMemoryCleaner and
  more) with exact commands, and which ones never to run unattended.

## Install

1. Copy the `pc-cleanup` folder into your Claude Code skills folder: `%USERPROFILE%\.claude\skills\pc-cleanup`.
2. Open Claude Code and say **"clean my PC"** or **"free up space"**.

Or run it yourself: `python pc-cleanup\scripts\cleanup.py scan`. Python 3.12+, Windows 10/11, nothing to install.
For the cloud move, install rclone and run `rclone config` once.

## Safety

Read `pc-cleanup/SKILL.md`. In short: dry run first, nothing big without your yes, no file deleted unless its cloud copy
is verified, no system or security setting changed. You are still responsible for what you approve. Back up first if in doubt.

MIT license.
