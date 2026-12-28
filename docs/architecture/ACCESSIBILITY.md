# Desktop accessibility baseline and verification

## Implemented baseline

- Skip-to-main-content link and named primary navigation landmark.
- Native keyboard-operable buttons, inputs, selects and forms.
- Visible keyboard focus, semantic status/error announcements and accessible labels for icon-only actions.
- High-contrast/forced-colors styles and reduced-motion handling.
- Playwright keyboard-navigation smoke test and axe-core WCAG 2.0/2.1/2.2 A/AA automated scan run in Windows CI.

## Required manual acceptance

Automated axe checks do not replace assistive-technology testing. Before accessibility can be marked fully accepted, test the complete desktop app with Windows Narrator and NVDA, including:
- Navigation landmark and heading hierarchy.
- Task creation, task actions, chat history and chat response announcements.
- Security Console, approvals, credential entry and error states.
- Voice controls and microphone state announcements.
- Focus order, focus restoration after dialogs/sections change, zoom/reflow.
- Windows High Contrast and reduced-motion settings on a real Windows 11 device.

Record tested screen reader versions, Windows build, findings and remediation in the release checklist. Do not claim full screen-reader conformance from automated scans alone.
