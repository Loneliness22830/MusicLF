"""Run on the oldest supported embedded Python (3.10) before signing an update."""
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1] / "src"
sources = sorted(root.rglob("*.py"))
for path in sources:
    compile(path.read_text(encoding="utf-8"), str(path), "exec")
print(f"Python {sys.version.split()[0]}: all {len(sources)} sources compile")
