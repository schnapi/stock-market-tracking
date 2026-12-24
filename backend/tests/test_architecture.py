from pathlib import Path

APP_ROOT = Path(__file__).parent.parent / "app"


def test_modules_do_not_import_legacy_api_dependencies() -> None:
    for source_file in (APP_ROOT / "modules").rglob("*.py"):
        content = source_file.read_text()
        assert "app.api.deps" not in content
        assert "app.models." not in content


def test_core_infrastructure_does_not_import_feature_modules() -> None:
    core_root = APP_ROOT / "core"
    for source_file in core_root.rglob("*.py"):
        content = source_file.read_text()
        assert "app.modules." not in content


def test_feature_modules_do_not_import_api_implementation() -> None:
    modules_root = APP_ROOT / "modules"
    for source_file in modules_root.rglob("*.py"):
        content = source_file.read_text()
        assert "app.api.routes" not in content
        assert "app.core.db.init_db" not in content


def test_admin_module_owns_admin_configuration() -> None:
    admin_root = APP_ROOT / "modules" / "admin"
    assert (admin_root / "setup.py").exists()
    assert (admin_root / "authentication.py").exists()
    assert (admin_root / "views.py").exists()
