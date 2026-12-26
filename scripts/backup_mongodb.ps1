$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$engineDir = Join-Path $projectRoot 'agent-engine'
$pythonExe = Join-Path $engineDir '.venv\Scripts\python.exe'
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$backupDir = Join-Path $projectRoot "backups\nova_ai_$stamp"
New-Item -ItemType Directory -Force -Path $backupDir | Out-Null

$script = @"
import json, pathlib, sys
from pymongo import MongoClient
from app.core.config import get_settings

out_dir = pathlib.Path(sys.argv[1])
settings = get_settings()
client = MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=3000)
db = client[settings.mongodb_db_name]
db.command('ping')

collections = ['agent_tasks', 'nova_memories', 'nova_settings', 'security_audit', 'nova_workflows', 'nova_devices']
summary = {}
for name in collections:
    docs = list(db[name].find({}))
    for d in docs:
        if '_id' in d:
            d['_id'] = str(d['_id'])
    out_file = out_dir / f'{name}.json'
    out_file.write_text(json.dumps(docs, indent=2, default=str), encoding='utf-8')
    summary[name] = len(docs)

(out_dir / 'manifest.json').write_text(json.dumps({'database': settings.mongodb_db_name, 'counts': summary}, indent=2), encoding='utf-8')
print(json.dumps({'backup_dir': str(out_dir), 'counts': summary}))
client.close()
"@

Push-Location $engineDir
try {
  $script | & $pythonExe - $backupDir
} finally {
  Pop-Location
}
