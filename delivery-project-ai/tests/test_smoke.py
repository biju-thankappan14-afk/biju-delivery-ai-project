from pathlib import Path


def test_core_project_files_exist():
    root = Path(__file__).resolve().parents[1]
    for relative in ["app.py", "src/ai.py", "src/db.py", "src/deliverables.py"]:
        assert (root / relative).is_file()


def test_terraform_and_workflows_exist():
    root = Path(__file__).resolve().parents[1]
    assert (root / "infra/terraform/main.tf").is_file()
    assert (root / ".github/workflows/ci.yml").is_file()
    assert (root / ".github/workflows/deploy.yml").is_file()
