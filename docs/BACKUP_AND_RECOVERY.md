# NOVA AI — Backup & Recovery

NOVA AI stores all persistent state in the local MongoDB database `nova_ai` (`agent_tasks`, `nova_memories`, `nova_settings`, `security_audit`, `nova_workflows`, `nova_devices`).

## Create a Backup

```powershell
powershell -ExecutionPolicy Bypass -File s:\My-Ai\NOVA-AI\scripts\backup_mongodb.ps1
```

Creates `s:\My-Ai\NOVA-AI\backups\nova_ai_<timestamp>\` containing JSON exports of every collection plus `manifest.json` with record counts.

## Restore from a Backup

```powershell
powershell -ExecutionPolicy Bypass -File s:\My-Ai\NOVA-AI\scripts\restore_mongodb.ps1 -BackupDir "s:\My-Ai\NOVA-AI\backups\nova_ai_<timestamp>"
```

## Notes
- Backups never include `.env` API keys. Store your `.env` separately in a secure password manager.
- Verify `manifest.json` counts after backup and before restoring.
