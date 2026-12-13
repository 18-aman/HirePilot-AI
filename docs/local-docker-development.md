# Isolated HirePilot development on Windows

The Compose project `hirepilot-local-dev` uses PostgreSQL 15 at `127.0.0.1:5433`, Redis 7 at `127.0.0.1:56379`, and the persistent volume `hirepilot-local-dev_pgdata`. Redis is an in-memory cache. The non-superuser role `hirepilot_dev` owns the development database of the same name and can create its schema. Synthetic tests use the separate `hirepilot_test` database and role. The ordinary roles have no public grants to connect to each other's databases.

The launcher reads only `.env.hirepilot-dev` and validates the exact local endpoints. Compose includes only PostgreSQL and Redis, on a dedicated bridge with loopback-only published ports. The bridge has ordinary container egress. The endpoint and launcher controls are independent of any host-wide firewall. Keep the generated file private, including from people who can inspect the Docker service configuration. [Docker Compose networking](https://docs.docker.com/reference/compose-file/networks/)

## Start and stop the services

```powershell
Set-Location 'C:\ai-interview-platform'
$python = '.\.venv\Scripts\python.exe'
$compose = @('--host', 'npipe:////./pipe/docker_engine', 'compose',
             '--env-file', '.env.hirepilot-dev', '-f', 'docker-compose.dev.yml')

# If the venv is absent, create it with a supported Python, for example:
# py -3.12 -m venv .venv
& $python dev\hirepilot.py configure
if ($LASTEXITCODE -ne 0) { throw 'Invalid development configuration.' }
Get-NetTCPConnection -State Listen -LocalPort 5433,56379 -ErrorAction SilentlyContinue
docker @compose ps -a
docker @compose config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Invalid Compose configuration.' }
docker @compose up -d --wait db redis
if ($LASTEXITCODE -ne 0) { throw 'Development services did not start.' }
```

On first startup, both ports should be free. On later starts, check that any existing listeners are the services shown by `docker @compose ps`. The generated file is ignored by Git and the example contains no passwords. Keep the generated credentials with the volume. PostgreSQL uses the bootstrap settings only when it initializes an empty volume.

```powershell
docker @compose stop db redis
docker @compose up -d --wait --no-recreate db redis
docker @compose restart db
```

Stop and restart preserve the named volume.

## Connect, migrate, and test

```powershell
docker @compose exec db psql -X -U hirepilot_dev -d hirepilot_dev
# Exit psql with \q
docker @compose exec -T redis redis-cli ping

# Install backend dependencies if the venv is incomplete.
& $python -m pip install -r requirements.txt
& $python dev\hirepilot.py migrate
if ($LASTEXITCODE -ne 0) { throw 'Migration failed.' }
Get-Content -Raw -LiteralPath dev\verify-schema.sql |
    docker @compose exec -T db psql -X -U hirepilot_dev -d hirepilot_dev -f -
if ($LASTEXITCODE -ne 0) { throw 'Schema verification failed.' }
& $python dev\hirepilot.py test -q -rs
```

The migration command runs the existing application migration runner directly, without starting FastAPI or provider workers. The ledger should list `0001_interview_states`, `0002_invitation_outbox`, `0003_phase8f_pilot`, and `0004_recruiter_jobs`. Installing the pilot tables leaves live providers offline. The test command sets the synthetic database credentials and local test ports. Append `tests/integration` to run only integration tests.

To test the Windows TCP login, enter the generated `HIREPILOT_DEV_PASSWORD` privately at the password prompt.

```powershell
$pg = 'C:\Program Files\PostgreSQL\18\bin'
& "$pg\psql.exe" -X -W -h 127.0.0.1 -p 5433 -U hirepilot_dev -d hirepilot_dev
```

## Start the backend and React recruiter workspace

Start the backend in one PowerShell window. The offline launcher disables the email dispatcher and blocks Groq chat, transcription, and external speech synthesis. Provider-dependent interview steps return errors unless local mocks are supplied.

```powershell
Set-Location 'C:\ai-interview-platform'
.\.venv\Scripts\python.exe dev\hirepilot.py serve
```

Start Vite in another PowerShell window with Node 24, as required by the frontend package. Open `http://127.0.0.1:5173/app/`. Stop either process with Ctrl+C.

```powershell
Set-Location 'C:\ai-interview-platform\frontend_react'
$env:HIREPILOT_API_TARGET = 'http://127.0.0.1:8000'
npm.cmd ci
npm.cmd run dev -- --port 5173 --strictPort
```

## Back up and restore

Use the PostgreSQL client tools inside the Docker database container so the archive and restore are compatible with its PostgreSQL major version. Work from the repository root with the Compose arguments defined above. The Windows PostgreSQL 18 dump/restore tools can emit settings that this PostgreSQL 15 destination does not recognize.

```powershell
$backupDir = Join-Path (Get-Location) 'hirepilot-dev-backups'
New-Item -ItemType Directory -Path $backupDir -Force | Out-Null
$stamp = Get-Date -Format yyyyMMdd_HHmmss
$containerArchive = "/tmp/hirepilot_dev_$stamp.dump"
$backup = Join-Path $backupDir "hirepilot_dev_$stamp.dump"
docker @compose exec -T db pg_dump -U hirepilot_dev -d hirepilot_dev -Fc -f $containerArchive
if ($LASTEXITCODE -ne 0) { throw 'Backup failed.' }
docker @compose exec -T db pg_restore --list $containerArchive
if ($LASTEXITCODE -ne 0) { throw 'Unable to read archive catalog.' }
docker @compose cp "db:$containerArchive" $backup
if ($LASTEXITCODE -ne 0 -or (Get-Item -LiteralPath $backup).Length -le 0) { throw 'Archive copy failed.' }
Get-FileHash -LiteralPath $backup -Algorithm SHA256
```

Restore into a new database in the isolated cluster. This preserves the active development database and the named volume. The development launcher continues to target `hirepilot_dev`.

```powershell
$recovery = "hirepilot_recovery_$(Get-Date -Format yyyyMMdd_HHmmss)"
$restoreArchive = "/tmp/$recovery.dump"
docker @compose cp $backup "db:$restoreArchive"
if ($LASTEXITCODE -ne 0) { throw 'Recovery archive copy failed.' }
docker @compose exec -T db createdb -U hirepilot_dev_admin -O hirepilot_dev $recovery
if ($LASTEXITCODE -ne 0) { throw 'Recovery database creation failed.' }
docker @compose exec -T db pg_restore -U hirepilot_dev -d $recovery --single-transaction --exit-on-error --no-owner --no-acl $restoreArchive
if ($LASTEXITCODE -ne 0) { throw 'Recovery restore failed.' }
docker @compose exec -T db psql -X -U hirepilot_dev -d $recovery -v ON_ERROR_STOP=1 -c 'SELECT version, applied_at FROM hirepilot_schema_migrations ORDER BY version;'
if ($LASTEXITCODE -ne 0) { throw 'Recovery ledger verification failed.' }
```

[PostgreSQL backup documentation](https://www.postgresql.org/docs/18/app-pgdump.html) · [PostgreSQL restore documentation](https://www.postgresql.org/docs/18/app-pgrestore.html)

## Setup verification

Docker reported PostgreSQL 15.20 and Redis 7.4.12 healthy on the configured loopback ports. The application role authenticated over Windows TCP and ran both migrations. The schema check confirmed the six application and ledger tables, the lifecycle indexes, and the validated key, foreign-key, and check constraints. A PostgreSQL container restart changed the server start time while both migration ledger timestamps and the volume were preserved. Running the migration command again left the ledger unchanged.

All 210 backend tests passed against the isolated setup, including the PostgreSQL and Redis integration cases. This setup verification ran only the database and cache services and left archive creation and restore for a separate exercise.
