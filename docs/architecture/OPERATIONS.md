# JARVIS Local Operations Guide

This is a planned operational guide. Commands will be filled with exact scripts as the implementation lands.

## First-run setup
1. Verify supported Windows edition/build.
2. Install required runtimes using pinned versions.
3. Run hardware and audio inventory.
4. Initialize app data directories.
5. Initialize and migrate local database.
6. Configure provider connections through the UI/OS credential vault.
7. Grant microphone and optional integration access.
8. Run health and permission self-tests.

## Startup
The desktop shell starts the backend host and waits for authenticated health readiness. It does not show ONLINE until required components report READY. Optional services may be NOT_CONFIGURED or DEGRADED without preventing unrelated capabilities.

## Shutdown
- Stop accepting new tasks.
- Cancel or checkpoint eligible work.
- Persist task and outbox state.
- Close voice sessions.
- Stop browser/native workers.
- Flush logs and database.
- Release audio devices.

## Safe mode
Safe mode starts the UI, local database and diagnostics, but disables wake-word, browser automation, code execution, external side effects and scheduled workflows until the user re-enables them.

## Backup and restore
- User chooses backup location.
- Database backup uses SQLite's supported backup mechanism or a consistent closed-state copy.
- Include settings and user-selected generated data.
- Exclude secrets unless OS-vault backup behavior is explicitly supported and secure.
- Verify backup integrity and restore to a temporary profile before declaring success.

## Incident response
1. Stop active automation.
2. Preserve correlation IDs and redacted diagnostics.
3. Disable affected provider/tool.
4. Identify last verified task state.
5. Restore backup only after inspecting affected data.
6. Record incident and regression test.

## Updates
- Verify signed update before install.
- Preserve user data.
- Backup before schema migration.
- Support rollback/recovery.
- Never bundle private signing keys in the repository or installer.