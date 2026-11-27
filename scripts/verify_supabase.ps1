. "$PSScriptRoot\supabase_common.ps1"
& .\.venv\Scripts\python.exe -m backend.cloud --verify
if ($LASTEXITCODE -ne 0) { throw 'Supabase read/write checks did not pass.' }
