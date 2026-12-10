import ast
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[2] / "app"


def _imported_app_modules(py_file: Path) -> list[str]:
    tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
    modules: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("app"):
                    modules.append(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("app"):
            modules.append(node.module)
    return modules


def _assert_allowed_imports(subdir: str, allowed_prefixes: tuple[str, ...]) -> None:
    target_dir = APP_ROOT / subdir
    for py_file in target_dir.rglob("*.py"):
        for mod in _imported_app_modules(py_file):
            allowed = any(
                mod == prefix or mod.startswith(f"{prefix}.")
                for prefix in allowed_prefixes
            )
            assert allowed, (
                f"{subdir} file {py_file} may only import {allowed_prefixes}, got {mod}"
            )


def test_domain_imports_nothing_from_outer_layers() -> None:
    _assert_allowed_imports("domain", ("app.domain",))


def test_usecases_import_only_domain_from_app() -> None:
    _assert_allowed_imports("usecases", ("app.domain", "app.usecases"))


def test_interface_does_not_import_infrastructure() -> None:
    _assert_allowed_imports(
        "interface",
        ("app.domain", "app.usecases", "app.interface", "app.shared", "app.config"),
    )


def test_shared_imports_only_domain_and_shared() -> None:
    _assert_allowed_imports("shared", ("app.domain", "app.shared"))


def test_config_imports_only_domain_and_config() -> None:
    _assert_allowed_imports("config", ("app.domain", "app.config"))
