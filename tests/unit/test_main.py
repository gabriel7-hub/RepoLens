import subprocess
import traceback
from unittest.mock import patch

from click.testing import CliRunner

from repolens.main import analyze


def test_cli_rejects_credentials_before_output_or_logging(caplog):
    sentinel = "fake-cli-token-42"
    url = f"https://{sentinel}@github.com/owner/repository"

    with (
        patch("repolens.utils.repo_loader.tempfile.mkdtemp") as mkdtemp,
        patch("repolens.utils.repo_loader.shutil.which", return_value="git"),
        patch("repolens.utils.repo_loader.subprocess.run"),
    ):
        result = CliRunner().invoke(analyze, [url, "--verbose"])

    assert result.exit_code != 0
    assert "Git Credential Manager" in result.output
    assert sentinel not in result.output
    assert sentinel not in caplog.text
    mkdtemp.assert_not_called()


def test_cli_rejects_malformed_remote_without_local_fallback():
    url = "https:/github.com/owner/repository"
    with (
        patch("repolens.graph.builder.run_analysis") as run_analysis,
        patch("repolens.utils.repo_loader.subprocess.run"),
    ):
        result = CliRunner().invoke(analyze, [url])

    assert result.exit_code != 0
    assert "GitHub repository URL" in result.output
    run_analysis.assert_not_called()


def test_cli_keeps_local_repository_analysis(tmp_path):
    local_repository = tmp_path / "local-repository"
    local_repository.mkdir()
    state = {
        "repo_name": local_repository.name,
        "repository_facts": None,
        "feasibility_result": None,
    }

    with (
        patch("repolens.main.run_analysis", return_value=state) as run_analysis,
        patch("repolens.main.generate_report", return_value="report.md"),
        patch("repolens.utils.repo_loader.tempfile.mkdtemp") as mkdtemp,
        patch("repolens.utils.repo_loader.subprocess.run") as subprocess_run,
    ):
        result = CliRunner().invoke(analyze, [str(local_repository)])

    assert result.exit_code == 0
    run_analysis.assert_called_once()
    assert run_analysis.call_args.args[0] == str(local_repository)
    mkdtemp.assert_not_called()
    subprocess_run.assert_not_called()


def test_cli_suppresses_sensitive_subprocess_failure_in_verbose_traceback(
    tmp_path, caplog
):
    sentinel = "fake-git-stderr-token-17"
    temp_dir = tmp_path / "checkout"
    temp_dir.mkdir()
    failure = subprocess.CalledProcessError(
        128,
        ["git", "clone", sentinel],
        stderr=f"fatal: helper output contained {sentinel}",
    )

    with (
        patch("repolens.utils.repo_loader.tempfile.mkdtemp", return_value=str(temp_dir)),
        patch("repolens.utils.repo_loader.shutil.which", return_value="git"),
        patch("repolens.utils.repo_loader.subprocess.run", side_effect=failure),
    ):
        result = CliRunner().invoke(
            analyze, ["https://github.com/owner/repository", "--verbose"]
        )

    assert result.exit_code != 0
    assert "Git failed to clone" in result.output
    assert sentinel not in result.output
    assert sentinel not in caplog.text
    assert result.exc_info is not None
    formatted_traceback = "".join(traceback.format_exception(*result.exc_info))
    assert sentinel not in formatted_traceback
    assert "CalledProcessError" not in formatted_traceback
    assert not temp_dir.exists()
