from __future__ import annotations

import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

import click
from click.testing import CliRunner

import vaultconfig
import vaultconfig.secrets
from vaultconfig.cli import main

_REPO_ROOT = Path(__file__).resolve().parents[1]
_RST_MARKDOWN_LINK = re.compile(
    r"\[[^\]]+\]\([^)]*\.rst(?:#[^)]*)?\)|" r"^\s*\[[^\]]+\]:\s*\S+\.rst(?:#[^\s]+)?",
    re.MULTILINE,
)
_MARKDOWN_LINK = re.compile(r"!?\[[^\]]*\]\((<[^>]+>|[^)]+)\)")
_REFERENCE_LINK = re.compile(r"^\s*\[[^\]]+\]:\s*(\S+)", re.MULTILINE)
_DOC_ROLE = re.compile(r"\{doc\}`([^`]+)`")
_TOCTREE = re.compile(r"```\{toctree\}[^\n]*\n(.*?)```", re.DOTALL)
_CLI_ROW = re.compile(r"^\|\s*`vaultconfig ([^`]+)`\s*\|", re.MULTILINE)
_AUTODOC = re.compile(
    r"^```\{auto(?:class|function|data)\}\s+(vaultconfig(?:\.[A-Za-z_]\w*)+)\s*$",
    re.MULTILINE,
)
_INTENTIONAL_PACKAGE_MODULE_EXPORTS = {"crypt", "obscure"}


def _markdown_files() -> list[Path]:
    return [
        _REPO_ROOT / "README.md",
        *_REPO_ROOT.joinpath("docs").rglob("*.md"),
        *_REPO_ROOT.joinpath("examples").rglob("*.md"),
    ]


def _local_target(source: Path, destination: str) -> Path | None:
    destination = destination.strip()
    if destination.startswith("<") and ">" in destination:
        destination = destination[1 : destination.index(">")]
    else:
        destination = destination.split(maxsplit=1)[0]

    parsed = urlsplit(destination)
    if parsed.scheme or parsed.netloc or not parsed.path:
        return None
    path = unquote(parsed.path)
    return (source.parent / path).resolve()


def test_user_facing_markdown_links_do_not_reference_rst_docs() -> None:
    for path in _markdown_files():
        text = path.read_text(encoding="utf-8")
        assert _RST_MARKDOWN_LINK.search(text) is None, (
            f"{path.relative_to(_REPO_ROOT)} contains a user-facing "
            "link to an .rst document"
        )


def test_local_markdown_links_resolve() -> None:
    for source in _markdown_files():
        text = source.read_text(encoding="utf-8")
        destinations = [match.group(1) for match in _MARKDOWN_LINK.finditer(text)]
        destinations.extend(match.group(1) for match in _REFERENCE_LINK.finditer(text))
        for destination in destinations:
            target = _local_target(source, destination)
            if target is not None:
                assert target.exists(), (
                    f"broken local Markdown link in {source.relative_to(_REPO_ROOT)}: "
                    f"{destination}"
                )


def test_myst_document_references_resolve() -> None:
    docs_root = _REPO_ROOT / "docs"
    for source in docs_root.rglob("*.md"):
        text = source.read_text(encoding="utf-8")
        for target in _DOC_ROLE.findall(text):
            target_path = target.split("#", 1)[0]
            if not Path(target_path).suffix:
                target_path += ".md"
            resolved = (source.parent / target_path).resolve()
            assert resolved.is_file(), (
                f"broken MyST doc reference in {source.relative_to(_REPO_ROOT)}: "
                f"{target}"
            )


def test_every_documentation_page_is_in_the_toctree() -> None:
    docs_root = _REPO_ROOT / "docs"
    text = (docs_root / "index.md").read_text(encoding="utf-8")
    documented = {
        line.strip()
        for block in _TOCTREE.findall(text)
        for line in block.splitlines()
        if line.strip() and not line.lstrip().startswith(":")
    }
    expected = {
        path.relative_to(docs_root).with_suffix("").as_posix()
        for path in docs_root.rglob("*.md")
        if path != docs_root / "index.md"
    }
    assert documented == expected


_MARKDOWN_HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$")


def _lines_without_fenced_code(text: str) -> list[str]:
    lines: list[str] = []
    fence_char: str | None = None
    fence_length = 0
    for line in text.splitlines():
        match = re.match(r"^\s{0,3}(`{3,}|~{3,})", line)
        if fence_char is None and match:
            marker = match.group(1)
            fence_char = marker[0]
            fence_length = len(marker)
            lines.append("__fenced_code_block__")
        elif fence_char is not None:
            if match and (
                match.group(1)[0] == fence_char and len(match.group(1)) >= fence_length
            ):
                fence_char = None
                fence_length = 0
            lines.append("")
        else:
            lines.append(line)
    return lines


def test_handwritten_markdown_has_one_title_and_nonempty_sections() -> None:
    generated = {
        _REPO_ROOT / "docs/architecture.md",
        _REPO_ROOT / "docs/changelog.md",
        _REPO_ROOT / "docs/cli-reference.md",
    }
    for source in _markdown_files():
        if source in generated:
            continue
        lines = _lines_without_fenced_code(source.read_text(encoding="utf-8"))
        headings = [
            (index, match.group(1))
            for index, line in enumerate(lines)
            if (match := _MARKDOWN_HEADING.match(line))
        ]
        assert sum(len(level) == 1 for _, level in headings) == 1, (
            f"{source.relative_to(_REPO_ROOT)} must have exactly one H1"
        )
        for index, level in headings:
            if len(level) == 1:
                continue
            first_content = next(
                (
                    line
                    for line in lines[index + 1 :]
                    if line.strip() and not line.lstrip().startswith("<!--")
                ),
                None,
            )
            assert first_content is not None and not _MARKDOWN_HEADING.match(
                first_content
            ), f"empty section in {source.relative_to(_REPO_ROOT)}: {lines[index]}"


def test_example_scripts_linked_from_readme_run(tmp_path: Path) -> None:
    readme = (_REPO_ROOT / "examples/README.md").read_text(encoding="utf-8")
    scripts = re.findall(r"^python (examples/[^\s]+\.py)$", readme, re.MULTILINE)
    assert scripts

    example_root = tmp_path / "examples"
    shutil.copytree(_REPO_ROOT / "examples", example_root)
    environment = os.environ.copy()
    python_path = [str(_REPO_ROOT), environment.get("PYTHONPATH", "")]
    environment["PYTHONPATH"] = os.pathsep.join(filter(None, python_path))
    environment["PYTHONIOENCODING"] = "cp1252"

    for relative_script in scripts:
        is_yaml_script = relative_script.startswith("examples/yaml_config/")
        if is_yaml_script and importlib.util.find_spec("yaml") is None:
            continue
        script = tmp_path / relative_script
        result = subprocess.run(
            [sys.executable, str(script)],
            check=False,
            cwd=tmp_path,
            env=environment,
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert result.returncode == 0, (
            f"{relative_script} exited {result.returncode}:\n{result.stderr}"
        )


def _leaf_commands(group: click.Group, prefix: tuple[str, ...] = ()) -> set[str]:
    result: set[str] = set()
    for name, command in group.commands.items():
        path = (*prefix, name)
        if isinstance(command, click.Group):
            result.update(_leaf_commands(command, path))
        else:
            result.add(" ".join(path))
    return result


def test_cli_reference_matches_click_command_tree() -> None:
    cli_doc = (_REPO_ROOT / "docs/cli.md").read_text(encoding="utf-8")
    documented = _CLI_ROW.findall(cli_doc)
    assert len(documented) == len(set(documented)), "duplicate CLI command in reference"
    actual = _leaf_commands(main)
    assert set(documented) == actual, (
        f"missing from CLI reference: {sorted(actual - set(documented))}; "
        f"not implemented: {sorted(set(documented) - actual)}"
    )


def test_api_reference_covers_package_exports() -> None:
    api_doc = (_REPO_ROOT / "docs/api.md").read_text(encoding="utf-8")
    targets = set(_AUTODOC.findall(api_doc))
    package_exports = {
        target.removeprefix("vaultconfig.")
        for target in targets
        if target.startswith("vaultconfig.") and len(target.split(".")) == 2
    }
    secret_exports = {
        target.removeprefix("vaultconfig.secrets.")
        for target in targets
        if target.startswith("vaultconfig.secrets.") and len(target.split(".")) == 3
    }
    expected_package = set(vaultconfig.__all__) - _INTENTIONAL_PACKAGE_MODULE_EXPORTS
    assert package_exports == expected_package
    assert _INTENTIONAL_PACKAGE_MODULE_EXPORTS <= set(vaultconfig.__all__)
    assert secret_exports == set(vaultconfig.secrets.__all__)


def test_quickstart_configuration_cli_example(tmp_path: Path) -> None:
    runner = CliRunner()
    config_dir = tmp_path / "app-config"

    initialized = runner.invoke(
        main,
        ["init", "--config-dir", str(config_dir), "--format", "toml"],
    )
    assert initialized.exit_code == 0, initialized.output

    changed = runner.invoke(
        main,
        [
            "set",
            "--config-dir",
            str(config_dir),
            "--create",
            "database",
            "host=localhost",
            "port=5432",
        ],
    )
    assert changed.exit_code == 0, changed.output

    fetched = runner.invoke(
        main,
        ["get", "--config-dir", str(config_dir), "database", "host"],
    )
    assert fetched.exit_code == 0, fetched.output
    assert "localhost" in fetched.output


def test_quickstart_secret_cli_example_uses_hidden_prompts(tmp_path: Path) -> None:
    runner = CliRunner()
    vault_file = tmp_path / "secrets.vault"
    passphrase = "a sufficiently long test passphrase"
    secret_value = "test-only-token-value"

    initialized = runner.invoke(
        main,
        ["secret", "init", "--vault-file", str(vault_file)],
        input=f"{passphrase}\n{passphrase}\n",
    )
    assert initialized.exit_code == 0, initialized.output

    created = runner.invoke(
        main,
        ["secret", "create", "service/token", "--vault-file", str(vault_file)],
        input=f"{passphrase}\n{secret_value}\n",
    )
    assert created.exit_code == 0, created.output
    assert secret_value not in created.output


def test_generated_cli_reference_is_current() -> None:
    result = subprocess.run(
        [sys.executable, "docs/generate_cli_reference.py", "--check"],
        check=False,
        cwd=_REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_passphrase_policy_documentation_matches_public_default() -> None:
    guide = (_REPO_ROOT / "docs/secrets.md").read_text(encoding="utf-8")
    reference = (_REPO_ROOT / "docs/cli-reference.md").read_text(encoding="utf-8")
    assert "--min-passphrase-length" in guide and "--min-passphrase-length" in reference
    assert (
        f"at least {vaultconfig.secrets.DEFAULT_MIN_PASSPHRASE_LENGTH} "
        "characters by default" in guide
    )


def test_quickstart_custom_passphrase_policy(tmp_path: Path) -> None:
    runner = CliRunner()
    path = tmp_path / "secrets.vault"
    phrase = "abcdefghij"
    value = "private-token"
    initialized = runner.invoke(
        main,
        ["secret", "init", "--vault-file", str(path), "--min-passphrase-length", "10"],
        input=f"{phrase}\n{phrase}\n",
    )
    assert initialized.exit_code == 0, initialized.output
    created = runner.invoke(
        main,
        ["secret", "create", "service/token", "--vault-file", str(path)],
        input=f"{phrase}\n{value}\n",
    )
    assert created.exit_code == 0, created.output
    assert phrase not in initialized.output + created.output
    assert value not in created.output
