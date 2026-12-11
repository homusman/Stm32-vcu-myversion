"""Host regression checks for firmware revision identity and incremental builds."""
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "git_version", ROOT / "scripts/generate_git_version.py")
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)


def git(root, *args):
    return subprocess.check_output(
        ["git", "-c", "user.name=Version Test", "-c",
         "user.email=version-test@example.invalid", *args], cwd=root,
        stderr=subprocess.DEVNULL, text=True).strip()


with tempfile.TemporaryDirectory(prefix="zv-version-") as directory:
    root = Path(directory)
    header = root / "obj/git_version.h"
    generator.generate(header, root)
    assert header.read_text().strip() == "#define ZV_GIT_REV unversioned"
    git(root, "init")
    tracked = root / "source.txt"
    tracked.write_text("first\n")
    git(root, "add", "source.txt")
    git(root, "commit", "-m", "First revision")
    first = git(root, "rev-parse", "--short=12", "HEAD")
    generator.generate(header, root)
    assert header.read_text().strip() == "#define ZV_GIT_REV g" + first
    timestamp = header.stat().st_mtime_ns
    generator.generate(header, root)
    assert header.stat().st_mtime_ns == timestamp
    tracked.write_text("second\n")
    generator.generate(header, root)
    assert header.read_text().strip().endswith(first + "-dirty")
    git(root, "add", "source.txt")
    generator.generate(header, root)
    assert header.read_text().strip().endswith(first + "-dirty")
    git(root, "commit", "-m", "Second revision")
    second = git(root, "rev-parse", "--short=12", "HEAD")
    assert first != second
    generator.generate(header, root)
    assert header.read_text().strip() == "#define ZV_GIT_REV g" + second

    # Compile the actual firmware version macro and verify its visible label.
    source = root / "version.cpp"
    source.write_text('''
#include <cstring>
#define STRINGIFY_INNER(x) #x
#define STRINGIFY(x) STRINGIFY_INNER(x)
#include "param_prj.h"
int main(int argc, char** argv) {
  return argc != 2 || std::strcmp(VERSTR, argv[1]);
}
''')
    exe = root / ("version.exe" if os.name == "nt" else "version")
    for token in ("g" + second, "g" + second + "-dirty", "unversioned"):
        header.write_text("#define ZV_GIT_REV " + token + "\n")
        subprocess.run(
            [os.environ.get("CXX", "g++"), "-std=c++11", "-Wall", "-Wextra",
             "-Werror", "-I" + str(ROOT / "include"), "-include", str(header),
             str(source), "-o", str(exe)], check=True)
        subprocess.run([str(exe), "4=2.40A-git." + token], check=True)
    print("version identity: passed")
