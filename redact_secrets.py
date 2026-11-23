"""
Replaces API-key-looking strings (OpenAI sk-..., Hugging Face hf_...) inside the dataset CSVs with [REDACTED_KEY],
so GitHub's secret scanning lets the push through. Works on raw bytes, so line endings and everything else stay untouched.

Run from the project root:   python redact_secrets.py
"""
import re
from pathlib import Path

PATTERN = re.compile(rb"(sk-(?:proj-|svcacct-|admin-)?[A-Za-z0-9_\-]{20,}|hf_[A-Za-z0-9]{30,})")

total = 0
for f in sorted(Path("data").rglob("*.csv")):
    raw = f.read_bytes()
    new, n = PATTERN.subn(b"[REDACTED_KEY]", raw)
    if n:
        f.write_bytes(new)
        total += n
        print(f"{n:3d} replaced in {f}")
print(f"\nDone: {total} strings redacted.")
