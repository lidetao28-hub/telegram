from pathlib import Path
import subprocess
import sys
import zipfile


def test_zip(tmp_path):
    script = Path("scripts/build_zip.py").resolve()
    assert script.is_file()

    def build():
        subprocess.run([sys.executable, str(script), str(tmp_path)], check=True)
        return next(tmp_path.glob("*.zip"))

    z = build()
    first = z.read_bytes()
    assert build().read_bytes() == first
    with zipfile.ZipFile(z) as f:
        assert f.testzip() is None
        assert set(f.namelist()) == {
            "telegram-task-router/" + name
            for name in (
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
            )
        }
        f.extractall(tmp_path)
    from hermes_cli.plugins_loader import load_package

    assert callable(
        load_package(tmp_path / "telegram-task-router", "ttr_zip_probe").register
    )
