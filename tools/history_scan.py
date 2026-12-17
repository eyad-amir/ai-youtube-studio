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
entries = [
    line.partition(" ")
    for line in git("rev-list", "--objects", "--all").decode().splitlines()
]
with subprocess.Popen(
    ["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
) as reader:
    for oid, _, name in entries:
        if not name:
            continue
        reader.stdin.write((oid + "\n").encode())
        reader.stdin.flush()
        identity, kind, size = reader.stdout.readline().split()
        data = reader.stdout.read(int(size))
        if (
            len(data) != int(size)
            or reader.stdout.read(1) != b"\n"
            or identity.decode() != oid
        ):
            raise RuntimeError("Incomplete Git object")
        if kind != b"blob":
            continue
        count += 1
        if secret.search(data) or re.search(
            r"(^|/)(\.env|\.keyfile|credentials\.json|client_secret.*\.json|token\.json|.*\.db)$",
            name,
            re.I,
        ):
            bad.append(name)
    reader.stdin.close()
    if reader.wait():
        raise RuntimeError("Git history read failed")
print("Scanned", count, "reachable blobs. Flagged paths:", sorted(set(bad)))
if bad:
    raise SystemExit(1)
