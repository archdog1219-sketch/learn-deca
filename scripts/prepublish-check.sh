#!/usr/bin/env bash
# Run before making the repository public, and before every release.
# Needs: gitleaks, trufflehog (brew install gitleaks trufflehog).
# Put anything personal you must never publish (your own email, name, home folder) in PERSONAL_PATTERNS, a regex.
set -u
fail=0
say() { printf '\n== %s\n' "$1"; }

say "1. Secrets in the whole history (gitleaks)"
gitleaks git --redact --no-banner --exit-code 1 . >/tmp/gitleaks.out 2>&1 && echo "clean" || { fail=1; grep -E "RuleID|File" /tmp/gitleaks.out | paste - - | sort | uniq -c | sort -rn | head -20; echo "Review each file; test fixtures with fake keys are expected, anything else is not."; }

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
if git grep -n -I -E "$pat" $(git rev-list --all) -- . ':!*.lock' 2>/dev/null | grep -v -E "bingxizhao39" | head -10 | grep .; then fail=1; else echo "none"; fi
echo "Commit authors:"; git log --all --format='  %an <%ae>' | sort -u

say "4. Files that should never be tracked"
git ls-files | grep -E "\.env$|\.env\.[a-z]+$|\.pem$|id_rsa|\.p12$|\.sqlite3?$|\.db$|\.gcode$|\.pdf$" | grep -v -E "\.env\.example|runtime-public\.pem|tests?/|docs/" && fail=1 || echo "none"

say "5. Workflow safety"
grep -rn "pull_request_target" .github/workflows && fail=1 || echo "no pull_request_target"
grep -rn "uses:" .github/workflows | grep -v -E "@[0-9a-f]{40}" | grep -v "uses: \./" && fail=1 || echo "all actions pinned to a commit"

[ $fail -eq 0 ] && echo && echo "READY: nothing blocking." || { echo; echo "NOT READY: fix the items above."; }
exit $fail
