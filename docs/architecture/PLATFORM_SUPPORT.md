# Platform support and pinned toolchains

Reviewed: 2026-12-28.

## Supported client baseline

| Area | Supported baseline | Notes |
|---|---|---|
| Windows client | Windows 11 25H2 (build 26200) or later, x64 | Windows 10 and ARM64 are not qualified release targets. |
| CI host | GitHub Actions `windows-2025` | CI host image is pinned by label, not an immutable VM image. |
| Python | 3.12.16 | Pinned in `.python-version` and backend CI. |
| Node.js | 26.15.1 LTS | Pinned in `.nvmrc` and frontend CI. |
| Rust | 1.101.0 stable | Pinned in `rust-toolchain.toml`. |
| .NET SDK | 10.0.405 LTS | Pinned in `global.json`; the UI Automation helper project is not yet present. |
| WebView2 | Microsoft Edge WebView2 Evergreen Runtime | Intentionally self-updating. A frozen Evergreen runtime patch would prevent timely security updates; installer/runtime detection and a minimum supported runtime check remain required. |

The Windows 11 client baseline is intentionally newer than Windows 10, which is outside the standard support window for general consumer editions. Reassess this table at each release.

## Hardware qualification

The target PC has not yet been measured by this repository workflow. Run `eng/collect-hardware-inventory.ps1` on the intended Windows machine and attach its sanitized JSON output to the engineering task. Do not infer GPU VRAM, audio devices, free disk space, or hardware tier from the CPU model alone.

Until that inventory and representative benchmarks exist, hardware tiers are **provisional**, not supported claims:

- Basic: cloud-provider workflows and lightweight local processing; GPU acceleration optional.
- Recommended: multitasking, local speech recognition and moderate local inference.
- High-performance: larger local models, GPU vision and concurrent media/document processing.

## Reproducibility and updates

- Toolchain version files are the source of truth.
- Update exact patch pins together with CI, smoke tests and this document.
- WebView2 Evergreen is the deliberate exception to exact runtime patch pinning.
- Production dependencies still require committed Python/npm/Cargo lockfiles and a reviewed license/advisory report before the dependency-review checklist item can be closed.

## Official release references

- [Python 3.12 release history](https://www.python.org/doc/versions/)
- [Node.js release schedule](https://nodejs.org/en/about/previous-releases)
- [Rust release notes](https://doc.rust-lang.org/releases.html)
- [.NET support policy](https://dotnet.microsoft.com/en-us/platform/support/policy)
- [WebView2 supported Windows versions](https://learn.microsoft.com/en-us/microsoft-edge/webview2/)
