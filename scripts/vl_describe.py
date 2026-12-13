"""Transcribe rendered PDF pages with Qwen-VL through the Bailian CLI (bl).

Usage:
    python scripts/vl_describe.py <prompt-file> <out-file> <image> [image ...]

The prompt is read from a UTF-8 file so that no non-ASCII text has to survive
cmd.exe quoting. Each image is sent separately; results are appended to
<out-file> as UTF-8 with a "=== <image>" separator.
"""
import shutil
import subprocess
import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    prompt = Path(sys.argv[1]).read_text(encoding="utf-8").strip()
    out_path = Path(sys.argv[2])
    images = sys.argv[3:]

    bl = shutil.which("bl") or shutil.which("bl.cmd") or shutil.which("bl.exe")
    if not bl:
        print("bl CLI not found on PATH", file=sys.stderr)
        return 1

    with out_path.open("w", encoding="utf-8") as out:
        for image in images:
            out.write("=== %s\n" % image)
            out.flush()
            proc = subprocess.run(
                [bl, "vision", "describe", "--image", image, "--prompt", prompt,
                 "--output", "text", "--biz-from", "bookmarks"],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            out.write((proc.stdout or "").strip() + "\n")
            if proc.returncode != 0:
                out.write("!!! exit=%d\n%s\n" % (proc.returncode, (proc.stderr or "").strip()))
            out.write("\n")
            out.flush()
            print("done %s (exit %d)" % (image, proc.returncode), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
