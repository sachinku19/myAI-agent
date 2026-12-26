param(
  [Parameter(Mandatory = $true)]
  [string]$BackupDir
)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path $BackupDir)) {
  Write-Error "Backup directory not found: $BackupDir"
  exit 1
}

$projectRoot = Split-Path -Parent $PSScriptRoot
$engineDir = Join-Path $projectRoot 'agent-engine'
$pythonExe = Join-Path $engineDir '.venv\Scripts\python.exe'

$script = @"
import json, pathlib, sys
from pymongo import MongoClient
from app.core.config import get_settings

in_dir = pathlib.Path(sys.argv[1])
settings = get_settings()
client = MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=3000)
db = client[settings.mongodb_db_name]
db.command('ping')

restored = {}
for jf in sorted(in_dir.glob('*.json')):
    if jf.name == 'manifest.json':
        continue
    name = jf.stem
    docs = json.loads(jf.read_text(encoding='utf-8'))
    if not docs:
        restored[name] = 0
        continue
    for d in docs:
        if '_id' in d and name != 'nova_settings':
            d.pop('_id', None)
    col = db[name]
    if name == 'nova_settings':
        for d in docs:
            col.update_one({'_id': d['_id']}, {'\$set': d}, upsert=True)
    else:
        col.insert_many(docs, ordered=False)
    restored[name] = len(docs)

print(json.dumps({'restored': restored}))
client.close()
"@

Push-Location $engineDir
try {
  $script | & $pythonExe - $BackupDir
} finally {
  Pop-Location
}
