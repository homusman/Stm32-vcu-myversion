"""Generate the firmware build identity without touching unchanged headers."""
from pathlib import Path
import subprocess
import sys


def revision(root):
    try:
        sha = subprocess.check_output(
            ["git", "rev-parse", "--short=12", "HEAD"], cwd=root,
            stderr=subprocess.DEVNULL, text=True).strip()
        if len(sha) < 12 or any(c not in "0123456789abcdef" for c in sha):
            return "unversioned"
        status = subprocess.run(
            ["git", "diff-index", "--quiet", "HEAD", "--"], cwd=root,
            stderr=subprocess.DEVNULL).returncode
        if status not in (0, 1):
            return "unversioned"
        return "g" + sha + ("-dirty" if status else "")
    except (OSError, subprocess.CalledProcessError):
        return "unversioned"


def generate(output, root):
    contents = "#define ZV_GIT_REV " + revision(root) + "\n"
    if output.exists() and output.read_text(encoding="utf-8") == contents:
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".tmp")
    temporary.write_text(contents, encoding="utf-8")
    temporary.replace(output)


if __name__ == "__main__":
    generate(Path(sys.argv[1]), Path(__file__).resolve().parents[1])
