from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_SUFFIXES = {
    ".sqlite", ".sqlite3", ".db", ".pem", ".key", ".p12", ".pfx",
    ".onnx", ".safetensors", ".pt", ".pth", ".exe", ".dll", ".so", ".dylib",
}
MAX_TRACKED_FILE_BYTES = 25 * 1024 * 1024


def main() -> int:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=ROOT,
        check=True,
        stdout=subprocess.PIPE,
    )
    paths = [Path(item.decode("utf-8")) for item in result.stdout.split(b"\0") if item]
    violations: list[str] = []
    for relative in paths:
        if relative.suffix.lower() in FORBIDDEN_SUFFIXES:
            violations.append(f"forbidden tracked artifact: {relative}")
            continue
        absolute = ROOT / relative
        if absolute.is_file() and absolute.stat().st_size > MAX_TRACKED_FILE_BYTES:
            violations.append(f"tracked file exceeds 25 MiB: {relative}")
    if violations:
        print("\n".join(violations), file=sys.stderr)
        return 1
    print(f"Artifact policy passed for {len(paths)} tracked files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
