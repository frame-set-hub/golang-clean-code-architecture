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


def test_domain_imports_nothing_from_outer_layers() -> None:
    domain_dir = APP_ROOT / "domain"
    for py_file in domain_dir.rglob("*.py"):
        for mod in _imported_app_modules(py_file):
            assert mod.startswith("app.domain"), (
                f"Domain file {py_file} must not import outer module {mod}"
            )


def test_usecases_import_only_domain_from_app() -> None:
    usecases_dir = APP_ROOT / "usecases"
    for py_file in usecases_dir.rglob("*.py"):
        for mod in _imported_app_modules(py_file):
            assert mod.startswith("app.domain") or mod.startswith("app.usecases"), (
                f"Usecase file {py_file} must only import domain/usecases, got {mod}"
            )
