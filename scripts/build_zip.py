from pathlib import Path
import sys
import zipfile
import hermes_yaml as yaml

root = Path(__file__).resolve().parents[1]
src = root / "telegram_task_router"
meta = yaml.safe_load((src / "plugin.yaml").read_text())
name = meta["name"]
assert name == "telegram-task-router"
out = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "dist"
out.mkdir(exist_ok=True, parents=True)
archive = out / f"{name}-{meta['version']}.zip"
files = [
    "__init__.py",
    "plugin.yaml",
    "router.example.json",
    "resolver.py",
    "store.py",
    "lanes.py",
    "delivery.py",
    "router.py",
    "compat_v110.py",
    "README.md",
    "docs/operations.md",
]
with zipfile.ZipFile(archive, "w") as z:
    for rel in sorted(files):
        base = root if rel in ("README.md", "docs/operations.md") else src
        path = base / rel
        if path.is_symlink() or not path.resolve().is_relative_to(base.resolve()):
            raise ValueError(rel)
        info = zipfile.ZipInfo(name + "/" + rel, (2026, 1, 1, 0, 0, 0))
        info.external_attr = 0o100644 << 16
        z.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
print(archive)
