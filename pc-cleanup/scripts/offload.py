"""Move photos and videos from a folder to cloud storage, and delete a local file only after the cloud copy is proven identical.

  python offload.py <folder> <rclone-remote:path>             # dry run: what would move, and how much
  python offload.py <folder> <rclone-remote:path> --apply     # copy, verify by hash, delete only the verified files
    [--min-age-days 3]   skip files changed in the last N days (default 3: work in progress stays put)

Needs rclone (https://rclone.org) with a remote already set up (`rclone config`), e.g. Google Drive as `gdrive:`.
Folder layout is kept: <folder>\\trip\\a.mp4 goes to <remote:path>/trip/a.mp4. Nothing is deleted on the remote.
Every deleted file is listed in offload-log.tsv next to this script: local path, remote path, size.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

MEDIA = {"." + e for e in ("jpg jpeg png heic heif webp gif tif tiff bmp raw cr2 cr3 nef arw dng "
                           "mp4 mov m4v mkv avi webm 3gp mts m2ts wmv flv mpg mpeg").split()}
SKIP_DIRS = {"node_modules", ".git", ".venv", "venv", "__pycache__", "$recycle.bin", "system volume information"}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        sys.exit(__doc__)
    src, dest = Path(args[0]).resolve(), args[1].rstrip("/")
    apply = "--apply" in sys.argv
    days = float(sys.argv[sys.argv.index("--min-age-days") + 1]) if "--min-age-days" in sys.argv[:-1] else 3
    cutoff = time.time() - days * 86400

    files = []
    for root, dirs, names in os.walk(src):
        dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS]
        for n in names:
            p = Path(root) / n
            try:
                st = p.stat()
            except OSError:
                continue
            if p.suffix.lower() in MEDIA and st.st_mtime < cutoff and not p.is_symlink():
                files.append((p, st.st_size, st.st_mtime))
    total = sum(s for _, s, _ in files)
    print(f"{len(files)} photos/videos, {total / 1024 ** 3:.1f} GB, unchanged for {days:g}+ days, under {src}")
    if not apply or not files:
        print("dry run: add --apply to copy, verify and delete")
        return
    rclone = os.environ.get("RCLONE") or shutil.which("rclone") or sys.exit(
        "rclone not found: install it (https://rclone.org), run `rclone config`, or set RCLONE to its full path")

    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as fl:
        for p, _, _ in files:
            fl.write("/" + p.relative_to(src).as_posix() + "\n")  # leading / so rclone never reads a line as a comment
        listing = fl.name
    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as mf:
        matched = mf.name

    print("copying (rclone; resumes if interrupted) ...")
    subprocess.run([rclone, "copy", str(src), dest, "--files-from", listing, "--transfers", "4", "-P"], check=False)
    print("verifying every file against the cloud copy's hash ...")
    subprocess.run([rclone, "check", str(src), dest, "--files-from", listing, "--one-way", "--match", matched], check=False)
    ok = {line.strip().replace("\\", "/") for line in open(matched, encoding="utf-8") if line.strip()}

    log = Path(__file__).with_name("offload-log.tsv")
    deleted = freed = 0
    with open(log, "a", encoding="utf-8") as out:
        for p, sz, mt in files:
            rel = p.relative_to(src).as_posix()
            if rel not in ok:
                continue
            try:
                st = p.stat()
                if st.st_size != sz or st.st_mtime != mt:
                    continue  # changed since it was copied: keep it
                p.unlink()
                out.write(f"{p}\t{dest}/{rel}\t{sz}\n")
                deleted += 1
                freed += sz
            except OSError as e:
                print(f"  kept (could not delete): {p}: {e}")
    os.unlink(listing)
    os.unlink(matched)
    print(f"deleted {deleted} of {len(files)} files after a hash match, freed {freed / 1024 ** 3:.1f} GB. Log: {log}")
    if deleted < len(files):
        print("files without a verified match were kept; run the same command again to retry them")


if __name__ == "__main__":
    main()
