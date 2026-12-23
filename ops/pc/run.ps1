# Allthatphone pricenote publisher (company PC, runs "claude -p" with an API key).
# ASCII only on purpose (Windows PowerShell 5.1 reads scripts without BOM as ANSI).
# Usage:  powershell -NoProfile -ExecutionPolicy Bypass -File run.ps1 [-DryRun]
#   -DryRun    : write the post, build and check, but do NOT commit, push or publish.
#   -CheckOnly : only verify that git, python, claude, the API key and the GitHub login work in this environment (costs a few cents).
param([switch]$DryRun, [switch]$CheckOnly)

$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$env:GIT_TERMINAL_PROMPT = '0'      # never wait for a typed password in an unattended run
$env:GCM_INTERACTIVE = 'never'

# ---- settings -------------------------------------------------------------
$Model      = 'claude-opus-5-5'   # same model as the old scheduled task
$BudgetUsd  = '6'                 # hard cap for one run (API credit)
$MaxTurns   = '150'
$RepoUrl    = 'https://github.com/allthatphone/allthatphone.github.io.git'
$Tools      = 'Read,Edit,Write,Glob,Grep,WebSearch,WebFetch'
# ---------------------------------------------------------------------------

$Root   = $PSScriptRoot
$Repo   = Join-Path $Root 'repo'
$Wt     = Join-Path $Root 'site-main'
$LogDir = Join-Path $Root 'logs'
$Lock   = Join-Path $Root 'run.lock'
$Status = Join-Path $Root 'LAST_STATUS.txt'
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$Stamp  = Get-Date -Format 'yyyyMMdd-HHmm'
$Log    = Join-Path $LogDir ($Stamp + '.log')

function Say([string]$m) {
    $line = '[{0}] {1}' -f (Get-Date -Format 'HH:mm:ss'), $m
    Add-Content -Path $Log -Value $line -Encoding UTF8
    Write-Host $line
}
function Finish([string]$state, [string]$m) {
    Say ($state + ': ' + $m)
    Set-Content -Path $Status -Value ($state + ' ' + $Stamp + ' ' + $m) -Encoding UTF8
    if (Test-Path $Lock) { Remove-Item $Lock -Force }
    if ($state -eq 'FAIL') { exit 1 } else { exit 0 }
}
function ResetRepo {
    & git -C $Repo reset --hard origin/source | Out-Null
    & git -C $Repo clean -fd | Out-Null
}

# ---- 0. guards ------------------------------------------------------------
if (Test-Path $Lock) {
    $age = (Get-Date) - (Get-Item $Lock).LastWriteTime
    if ($age.TotalMinutes -lt 90) { Say 'another run is in progress (run.lock) - exit'; exit 0 }
    Remove-Item $Lock -Force
}
Set-Content -Path $Lock -Value $Stamp -Encoding ASCII

if (-not $env:ANTHROPIC_API_KEY) {
    Finish 'FAIL' 'ANTHROPIC_API_KEY is not set for this Windows user. Nothing was run (the plan login is never used by this script).'
}
# git may be missing from the normal Windows PATH (2026-12-07: only the Codex bundled git exists on this PC)
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    $cands = @('C:\Program Files\Git\cmd\git.exe', (Join-Path $env:LOCALAPPDATA 'Programs\Git\cmd\git.exe'))
    $codex = Join-Path $env:USERPROFILE '.cache\codex-runtimes'
    if (Test-Path $codex) {
        $cands += @(Get-ChildItem -Path $codex -Filter git.exe -Recurse -Depth 8 -ErrorAction SilentlyContinue | Where-Object { $_.FullName -like '*\git\cmd\git.exe' } | ForEach-Object { $_.FullName })
    }
    foreach ($c in $cands) {
        if ($c -and (Test-Path $c)) { $env:PATH = (Split-Path $c) + ';' + $env:PATH; Say ('git not in PATH - using ' + $c); break }
    }
}
foreach ($cmd in 'git', 'python', 'claude') {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) { Finish 'FAIL' ($cmd + ' was not found in PATH') }
}

if ($CheckOnly) {
    $cv = (& claude --version | Out-String).Trim()
    Say ('claude version: ' + $cv)
    $pushOk = 'repo not cloned yet - push login not tested'
    if (Test-Path (Join-Path $Repo '.git')) {
        $pd = (& git -C $Repo push --dry-run origin source 2>&1 | Out-String)
        if (($LASTEXITCODE -eq 0) -or ($pd -match 'rejected')) { $pushOk = 'github login ok' } else { Finish 'FAIL' ('github push login failed in this environment: ' + $pd.Trim()) }
    }
    Say $pushOk
    $t = (& claude -p 'Reply with the single word OK.' --model $Model --permission-mode dontAsk --max-turns 1 --max-budget-usd '0.5' | Out-String).Trim()
    if ($LASTEXITCODE -ne 0) { Finish 'FAIL' ('claude test call failed: ' + $t) }
    Say ('claude test reply: ' + $t)
    Finish 'CHECK-OK' ('git, python, claude, API key work here; ' + $pushOk)
}

# 2026-12-10: on weekdays the cloud daily check pushes to the same repository at about 19:40-19:45
# (ops/log.md, ops/sheet-pending.csv). A run started at 19:41 collided with it on 12/08 and 12/10 and the
# post was thrown away. So a run that starts between 19:30 and 19:52 waits until 19:52 before it syncs.
$t0 = Get-Date
if ((-not $DryRun) -and ($t0.Hour -eq 19) -and ($t0.Minute -ge 30) -and ($t0.Minute -lt 52)) {
    $waitSec = [int](($t0.Date.AddHours(19).AddMinutes(52) - $t0).TotalSeconds)
    if ($waitSec -gt 0) { Say ('waiting ' + $waitSec + ' seconds for the cloud daily check to finish'); Start-Sleep -Seconds $waitSec }
}

# ---- 1. repository --------------------------------------------------------
if (-not (Test-Path (Join-Path $Repo '.git'))) {
    Say 'cloning repository (first run)'
    & git clone --branch source $RepoUrl $Repo
    if ($LASTEXITCODE -ne 0) { Finish 'FAIL' 'git clone failed' }
}
& git -C $Repo fetch origin
if ($LASTEXITCODE -ne 0) { Finish 'FAIL' 'git fetch failed (network or GitHub login)' }
& git -C $Repo checkout source | Out-Null
ResetRepo
foreach ($f in 'ops\.commit-msg.txt', 'ops\.skip-reason.txt', 'ops\.check-output.txt') {
    $p = Join-Path $Repo $f
    if (Test-Path $p) { Remove-Item $p -Force }
}
if (-not (Test-Path (Join-Path $Repo 'ops\LOCAL_PUBLISH_PROMPT.md'))) { Finish 'FAIL' 'ops/LOCAL_PUBLISH_PROMPT.md is missing in the repository' }

& python -c "import yaml, markdown" 2>$null
if ($LASTEXITCODE -ne 0) {
    Say 'installing python packages (pyyaml, markdown)'
    & python -m pip install --user pyyaml markdown | Out-Null
    & python -c "import yaml, markdown" 2>$null
    if ($LASTEXITCODE -ne 0) { Finish 'FAIL' 'python packages pyyaml/markdown are missing and could not be installed' }
}

# ---- 2. write one post with Claude (API key) ------------------------------
$now = Get-Date -Format 'yyyy-MM-dd HH:mm'
$dow = (Get-Date).DayOfWeek.ToString()
$prompt = 'Read the file ops/LOCAL_PUBLISH_PROMPT.md (UTF-8, Korean) in the current directory and follow it exactly. Current local time in Korea: ' + $now + ' (' + $dow + ').'
Say ('claude run start, model ' + $Model + ', dry run: ' + $DryRun.IsPresent)
Push-Location $Repo
$out = & claude -p $prompt --model $Model --permission-mode dontAsk --allowedTools $Tools --max-turns $MaxTurns --max-budget-usd $BudgetUsd --output-format json
$code = $LASTEXITCODE
Pop-Location
$out | Out-File -FilePath (Join-Path $LogDir ($Stamp + '.claude.json')) -Encoding UTF8
if ($code -ne 0) { ResetRepo; Finish 'FAIL' ('claude exited with code ' + $code + ' (see logs\' + $Stamp + '.claude.json)') }

$msgFile  = Join-Path $Repo 'ops\.commit-msg.txt'
$skipFile = Join-Path $Repo 'ops\.skip-reason.txt'
if (-not (Test-Path $msgFile)) {
    if (Test-Path $skipFile) { Copy-Item $skipFile (Join-Path $LogDir ($Stamp + '.skip.txt')) -Force }
    ResetRepo
    Finish 'SKIP' 'no post was written this run (see logs\*.skip.txt or *.claude.json)'
}

# ---- 3. build and check (one repair attempt) ------------------------------
function BuildAndCheck {
    Push-Location $Repo
    $b = & python build.py 2>&1 | Out-String
    $bc = $LASTEXITCODE
    $c = ''
    $cc = 1
    if ($bc -eq 0) { $c = & python ops/check.py 2>&1 | Out-String; $cc = $LASTEXITCODE }
    Pop-Location
    $ok = ($bc -eq 0) -and ($cc -eq 0) -and ($c -match ', \S* 0')
    return @{ ok = $ok; text = ($b + "`n" + $c) }
}
$r = BuildAndCheck
if (-not $r.ok) {
    Say 'build/check failed - one repair attempt'
    Set-Content -Path (Join-Path $Repo 'ops\.check-output.txt') -Value $r.text -Encoding UTF8
    $fix = 'The build or ops/check.py failed after you wrote a new post. Read ops/.check-output.txt (UTF-8) and ops/LOCAL_PUBLISH_PROMPT.md, then fix only the post you just wrote (and the ops files you changed) so the build and check pass. Do not touch build.py, ops/check.py or unrelated posts.'
    Push-Location $Repo
    $out2 = & claude -p $fix --model $Model --permission-mode dontAsk --allowedTools $Tools --max-turns 60 --max-budget-usd '2' --output-format json
    Pop-Location
    $out2 | Out-File -FilePath (Join-Path $LogDir ($Stamp + '.claude-fix.json')) -Encoding UTF8
    $r = BuildAndCheck
    if (-not $r.ok) {
        Set-Content -Path (Join-Path $LogDir ($Stamp + '.check.txt')) -Value $r.text -Encoding UTF8
        ResetRepo
        Finish 'FAIL' 'build/check still failing after repair - nothing was published'
    }
}
Say 'build and check passed'
if (Test-Path (Join-Path $Repo 'ops\.check-output.txt')) { Remove-Item (Join-Path $Repo 'ops\.check-output.txt') -Force }

if ($DryRun) {
    Copy-Item $msgFile (Join-Path $LogDir ($Stamp + '.commit-msg.txt')) -Force
    & git -C $Repo status --short | Out-File -FilePath (Join-Path $LogDir ($Stamp + '.changed-files.txt')) -Encoding UTF8
    Finish 'DRYRUN-OK' 'post written, build and check passed. Nothing was committed or published. Changed files are still in repo\ until the next run.'
}

# ---- 4. commit and push source --------------------------------------------
$msgCopy = Join-Path $LogDir ($Stamp + '.commit-msg.txt')
Move-Item $msgFile $msgCopy -Force
& git -C $Repo add -A
& git -C $Repo -c user.name='Claude (company PC)' -c user.email='noreply@anthropic.com' -c i18n.commitEncoding=utf-8 commit -q -F $msgCopy
if ($LASTEXITCODE -ne 0) { ResetRepo; Finish 'FAIL' 'git commit failed' }
& git -C $Repo push origin source
if ($LASTEXITCODE -ne 0) {
    Say 'push rejected - pull --rebase and retry once'
    # 2026-12-08: the rebase needs a committer identity too (the commit above passes one inline; a missing global git user would make the rebase fail), and its output is logged.
    $pr = & git -C $Repo -c user.name='Claude (company PC)' -c user.email='noreply@anthropic.com' pull --rebase origin source 2>&1 | Out-String
    $prc = $LASTEXITCODE
    if ($prc -ne 0) {
        Say ('pull --rebase failed: ' + (($pr -replace '\s+', ' ').Trim()))
        & git -C $Repo rebase --abort 2>&1 | Out-Null
        ResetRepo
        Finish 'FAIL' 'pull --rebase failed - nothing was published (see the log line above)'
    }
    $r = BuildAndCheck
    if (-not $r.ok) { ResetRepo; Finish 'FAIL' 'check failed after rebase - nothing was published' }
    & git -C $Repo push origin source
    if ($LASTEXITCODE -ne 0) { Finish 'FAIL' 'git push to source failed (GitHub login?) - commit is local only' }
}
Say 'source pushed'

# ---- 5. publish dist to main ----------------------------------------------
if (-not (Test-Path (Join-Path $Wt '.git'))) {
    & git -C $Repo worktree prune
    & git -C $Repo worktree add -B main $Wt origin/main
    if ($LASTEXITCODE -ne 0) { Finish 'FAIL' 'could not create the main worktree (source is pushed, site not updated)' }
}
& git -C $Wt fetch origin
& git -C $Wt reset --hard origin/main | Out-Null
$dist = Join-Path $Repo 'dist'
if (-not (Test-Path (Join-Path $dist 'index.html'))) { Finish 'FAIL' 'dist\index.html missing (source is pushed, site not updated)' }
& robocopy $dist $Wt /MIR /XD .git /XF .git /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { Finish 'FAIL' 'robocopy failed (source is pushed, site not updated)' }
& git -C $Wt add -A
& git -C $Wt -c user.name='Claude (company PC)' -c user.email='noreply@anthropic.com' commit -q -m ('publish ' + $Stamp + ' (company PC)')
# 2026-12-23: main push failed once with no reason in the log -> log the git message, then fetch + rebuild the commit on the newest origin/main and retry once
$mp = & git -C $Wt push origin HEAD:main 2>&1 | Out-String
if ($LASTEXITCODE -ne 0) {
    Say ('main push failed: ' + (($mp -replace '\s+', ' ').Trim()))
    Start-Sleep -Seconds 20
    & git -C $Wt fetch origin
    & git -C $Wt reset --hard origin/main | Out-Null
    & robocopy $dist $Wt /MIR /XD .git /XF .git /NFL /NDL /NJH /NJS /NP | Out-Null
    & git -C $Wt add -A
    & git -C $Wt -c user.name='Claude (company PC)' -c user.email='noreply@anthropic.com' commit -q -m ('publish ' + $Stamp + ' (company PC, retry)')
    $mp = & git -C $Wt push origin HEAD:main 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) {
        Say ('main push retry failed: ' + (($mp -replace '\s+', ' ').Trim()))
        Finish 'FAIL' 'git push to main failed (source is pushed, site not updated)'
    }
    Say 'main push ok on retry'
}

Finish 'OK' 'post published (source and main pushed)'
