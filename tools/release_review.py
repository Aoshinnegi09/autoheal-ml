"""Read release candidates only. Never open ignored files or print matching text."""

import hashlib
import json
import re
import subprocess
from pathlib import Path


def files(*args: str) -> set[str]:
    return set(subprocess.check_output(["git", "ls-files", "-z", *args], text=True).split("\0")) - {
        ""
    }


tracked = files("--cached")
others = files("--others", "--exclude-standard")
modified = files("--modified")
print("tracked, modified, untracked", len(tracked), len(modified), len(others))
unsafe = re.compile(
    r"(?i)(^|/)(secrets?|\.env(?!\.example$)|\.ssh|credentials|\.aws|\.venv|runs|node_modules|\.tools)(/|\.|$)|\.(key|pem|xml|dump|sqlite|pkl|ubj|env|pfx|log|db)$"
)
secret = re.compile(
    r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----|(?:ghp_|github_pat_|AKIA|sk-live-|Bearer )[\w.-]{20,}|postgres(?:ql)?://[^\s:/]+:[^\s@]+@"
)
machine = re.compile(r"(?:/home/[\w.-]+/|[A-Z]:[\\/]+Users[\\/]+)", re.I)
manifest = []
blocked = False
for name in sorted(tracked | others):
    path = Path(name)
    flags = []
    if (
        unsafe.search(name)
        or path.is_symlink()
        or not path.is_file()
        or path.stat().st_size > 2**20
    ):
        flags.append("excluded")
        blocked = True
    elif path.suffix == ".png":
        flags.append("visual")
    else:
        data = path.read_bytes()
        if b"\0" in data or secret.search(data.decode("utf8", "replace")):
            if (
                name == "tests/unit/test_logging.py"
                and hashlib.sha256(data).hexdigest()
                == "461b9258204fea1e1db90d53a974d7892b7f85c8967d1341f11aa220b5592c1f"
            ):
                flags.append("review-redaction-fixture")
            else:
                flags.append("sensitive-or-binary")
                blocked = True
        elif machine.search(data.decode("utf8", "replace")):
            flags.append("host")
        if any(line.endswith((b" ", b"\t")) for line in data.splitlines()):
            flags.append("whitespace")
    if flags:
        print(",".join(flags), name)
    status = "U" if name in others else "M" if name in modified else "T"
    manifest.append(f"{status} {','.join(flags) or 'include'} {name}")
lock = json.loads(Path("frontend/package-lock.json").read_text())
assert lock["lockfileVersion"] == 3
for key, entry in lock["packages"].items():
    if key:
        if entry.get("inBundle"):
            assert key.startswith("node_modules/@tailwindcss/oxide-wasm32-wasi/node_modules/")
            continue
        assert entry["resolved"].startswith("https://registry.npmjs.org/")
        assert re.fullmatch("sha512-[A-Za-z0-9+/]{86}==", entry["integrity"])
print("registry entries", sum("integrity" in x for x in lock["packages"].values()))
if blocked:
    raise SystemExit("Manual review required")
print("\n".join(manifest))
