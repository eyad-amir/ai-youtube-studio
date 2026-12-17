"""Check reachable Git blobs for common token signatures without printing values."""

import re
import subprocess


def git(*args):
    return subprocess.check_output(["git", *args])


secret = re.compile(
    rb"AIza[\w-]{35}|GOCSPX-[\w-]{20,}|ya29\.[\w.-]{30,}|gh[pousr]_[\w]{32,}|github_pat_[\w]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|AKIA[A-Z0-9]{16}"
)
bad = []
count = 0
for entry in git("rev-list", "--objects", "--all").decode().splitlines():
    oid, _, name = entry.partition(" ")
    if not name or git("cat-file", "-t", oid).strip() != b"blob":
        continue
    count += 1
    data = git("cat-file", "blob", oid)
    if secret.search(data) or re.search(
        r"(^|/)(\.env|\.keyfile|credentials\.json|client_secret.*\.json|token\.json|.*\.db)$",
        name,
        re.I,
    ):
        bad.append(name)
print("Scanned", count, "reachable blobs. Flagged paths:", sorted(set(bad)))
if bad:
    raise SystemExit(1)
