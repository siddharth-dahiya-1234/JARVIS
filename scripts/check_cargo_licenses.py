from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "apps" / "desktop" / "src-tauri" / "Cargo.toml"


def main() -> int:
    result = subprocess.run(
        ["cargo", "metadata", "--format-version", "1", "--manifest-path", str(MANIFEST)],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    metadata = json.loads(result.stdout)
    workspace_members = set(metadata.get("workspace_members", []))
    missing: list[str] = []
    inventory: list[dict[str, str]] = []
    for package in metadata.get("packages", []):
        if package.get("id") in workspace_members:
            continue
        license_value = package.get("license") or package.get("license_file")
        if not license_value:
            missing.append(f'{package.get("name")}@{package.get("version")}')
        else:
            inventory.append({
                "name": package["name"],
                "version": package["version"],
                "license": str(license_value),
            })
    print(json.dumps({"dependency_count": len(inventory), "dependencies": inventory}, indent=2))
    if missing:
        print("Dependencies without declared license metadata: " + ", ".join(missing), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
