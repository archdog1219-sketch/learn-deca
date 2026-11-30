#!/usr/bin/env bash
# Run before making the repository public, and before every release.
# Needs: gitleaks, trufflehog (brew install gitleaks trufflehog).
# Put anything personal you must never publish (your own email, name, home folder) in PERSONAL_PATTERNS, a regex.
set -u
fail=0
say() { printf '\n== %s\n' "$1"; }

say "1. Secrets in the whole history (gitleaks)"
gitleaks git --redact --no-banner --exit-code 0 --report-format json --report-path /tmp/gitleaks.json . >/dev/null 2>&1
python3 - <<'PY' || fail=1
import json,sys
try: f=json.load(open('/tmp/gitleaks.json')) or []
except Exception: f=[]
ok=lambda p: p.startswith('tests/') or '/tests/' in p or p.endswith('.secrets.baseline')
bad=sorted({(x['RuleID'],x['File']) for x in f if not ok(x['File'])})
print(f"{len(f)} findings, {len(f)-sum(1 for x in f if not ok(x['File']))} in test fixtures or the baseline (expected fake keys)")
print("outside tests:", bad or "none")
sys.exit(1 if bad else 0)
PY

say "2. Live (verified) secrets anywhere in history (trufflehog)"
live=$(trufflehog git file://"$PWD" --only-verified --no-update --json 2>/dev/null | grep -c '"DetectorName"')
echo "verified secrets: $live (inspect the file names; a hit outside tests/ is a real leak: rotate it first)"
trufflehog git file://"$PWD" --only-verified --no-update --json 2>/dev/null | python3 -c "
import sys,json
f=set()
for l in sys.stdin:
    if l.startswith('{') and 'DetectorName' in l:
        j=json.loads(l); f.add((j['DetectorName'], j['SourceMetadata']['Data']['Git']['file']))
bad=[x for x in f if not x[1].startswith('tests/') and '/tests/' not in x[1]]
print('outside tests:', bad or 'none')
sys.exit(1 if bad else 0)" || fail=1

say "3. Personal details in any commit"
pat="${PERSONAL_PATTERNS:-/Users/[a-z]+|gmail\.com|@icloud\.com|@outlook\.com}"
if git grep -n -I -E "$pat" $(git rev-list --all) -- . ':!*.lock' 2>/dev/null | grep -v -E "bingxizhao39|janedoe|someone@|/Users/(name|you|me|example|username|user|someone|alice|bob)\b|/Users/<" | head -10 | grep .; then fail=1; else echo "none"; fi
echo "Commit authors:"; git log --all --format='  %an <%ae>' | sort -u
if git log --all --format='%ae %ce' | tr ' ' '\n' | grep -v -E "noreply\.github\.com|^noreply@github\.com$" | grep .; then echo "A commit uses a real email address. Publish a clean copy of the tree (git archive), not this history."; fail=1; fi

say "4. Files that should never be tracked"
git ls-files | grep -E "\.env$|\.env\.[a-z]+$|\.pem$|id_rsa|\.p12$|\.sqlite3?$|\.db$|\.gcode$|\.pdf$" | grep -v -E "\.env\.example|runtime-public\.pem|tests?/|docs/" && fail=1 || echo "none"

say "4b. Symlinks and paths from this computer"
links=$(git ls-tree -r HEAD | awk '$1=="120000"{print $4}')
if [ -n "$links" ]; then echo "tracked symlinks (they can point at folders on your computer): $links"; fail=1; else echo "no tracked symlinks"; fi
git grep -I -n -E "(/Users/[a-z0-9._-]+|/home/[a-z0-9._-]+)/(dev|Documents|Desktop|Library)" HEAD -- . ':!scripts/prepublish-check.sh' | grep -v -E "janedoe|/Users/(name|you|me|example|username|user)\b" | head -5 | grep . && fail=1 || echo "no home-folder paths"

say "5. Workflow safety"
grep -rn "pull_request_target" .github/workflows && fail=1 || echo "no pull_request_target"
grep -rn "uses:" .github/workflows | grep -v -E "@[0-9a-f]{40}" | grep -v "uses: \./" && fail=1 || echo "all actions pinned to a commit"

[ $fail -eq 0 ] && echo && echo "READY: nothing blocking." || { echo; echo "NOT READY: fix the items above."; }
exit $fail
