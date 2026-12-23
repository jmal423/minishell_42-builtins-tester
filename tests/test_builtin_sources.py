from __future__ import annotations

# pyright: reportMissingImports=false

import os
from pathlib import Path

import pytest

from tests.common import BUILTINS_DIR, TARGET_ROOT, sort_lines
from tests.source_harness import SourceCase, assert_source_case_matches, ensure_libft_built


def _resolve_requested_file() -> Path | None:
	raw_file = os.environ.get("TEST_FILE")
	if not raw_file:
		return None
	path = Path(raw_file).expanduser()
	if path.is_absolute():
		resolved = path.resolve()
	else:
		candidate_from_target = (TARGET_ROOT / path).resolve()
		candidate_from_cwd = (Path.cwd() / path).resolve()
		if candidate_from_target.is_file():
			resolved = candidate_from_target
		elif candidate_from_cwd.is_file():
			resolved = candidate_from_cwd
		else:
			resolved = candidate_from_target
	if not resolved.is_file():
		pytest.exit(f"test file not found: {resolved}", returncode=1)
	if resolved.suffix != ".c":
		pytest.exit(
			f"singular-file tester expects a C source file, got: {resolved}\n"
			"Use a builtin source such as src/builtins/ft_echo.c.",
			returncode=1,
		)
	return resolved


REQUESTED_FILE = _resolve_requested_file()


def prepare_cd_case(workdir: Path) -> None:
	(workdir / "nested").mkdir()


def expected_pwd_stdout(workdir: Path) -> str:
	return f"{workdir}\n"


def expected_env_output(workdir: Path) -> str:
	return (
		f"HOME={workdir}\n"
		f"PWD={workdir}\n"
		"TERM=xterm\n"
		"USER=tester\n"
	)


def expected_export_output(workdir: Path) -> str:
	return (
		"BASE=1\n"
		"MINI_TEST=42\n"
		"PATH=/usr/bin:/bin\n"
	)


def expected_cd_output(workdir: Path) -> str:
	return (
		f"HOME={workdir}\n"
		f"OLDPWD={workdir}\n"
		f"PWD={workdir / 'nested'}\n"
	)


def expected_unset_output(_: Path) -> str:
	return "KEEP=1\n"


ALL_CASES = [
	SourceCase(
		case_id="echo",
		name="echo prints words",
		source_file=BUILTINS_DIR / "ft_echo.c",
		mode="echo",
		args=("echo", "-n", "hello", "world"),
		expected_stdout="hello world",
	),
	SourceCase(
		case_id="cd",
		name="cd updates environment",
		source_file=BUILTINS_DIR / "ft_cd.c",
		extra_sources=(BUILTINS_DIR / "ft_cd_utils.c", BUILTINS_DIR / "ft_cd_update.c"),
		mode="cd",
		args=("cd", "nested"),
		initial_env=(
			("HOME", lambda workdir: str(workdir)),
			("OLDPWD", "/tmp/old"),
			("PWD", lambda workdir: str(workdir)),
		),
		setup=prepare_cd_case,
		stdout_normalizer=sort_lines,
		expected_stdout=expected_cd_output,
	),
	SourceCase(
		case_id="pwd",
		name="pwd prints the working directory",
		source_file=BUILTINS_DIR / "ft_pwd.c",
		mode="pwd",
		args=("pwd",),
		expected_stdout=expected_pwd_stdout,
	),
	SourceCase(
		case_id="export",
		name="export stores a variable",
		source_file=BUILTINS_DIR / "ft_export.c",
		extra_sources=(BUILTINS_DIR / "ft_export_utils.c",),
		mode="export",
		args=("export", "MINI_TEST=42"),
		initial_env=(
			("BASE", "1"),
			("PATH", "/usr/bin:/bin"),
		),
		stdout_normalizer=sort_lines,
		expected_stdout=expected_export_output,
	),
	SourceCase(
		case_id="env",
		name="env lists the environment",
		source_file=BUILTINS_DIR / "ft_env.c",
		mode="env",
		args=("env",),
		# env_from_envp() in ft_env.c calls into the export code
		extra_sources=(BUILTINS_DIR / "ft_export.c", BUILTINS_DIR / "ft_export_utils.c"),
		initial_env=(
			("HOME", lambda workdir: str(workdir)),
			("PWD", lambda workdir: str(workdir)),
			("TERM", "xterm"),
			("USER", "tester"),
		),
		stdout_normalizer=sort_lines,
		expected_stdout=expected_env_output,
	),
	SourceCase(
		case_id="unset",
		name="unset removes one variable",
		source_file=BUILTINS_DIR / "ft_unset.c",
		mode="unset",
		args=("unset", "REMOVE_ME"),
		initial_env=(
			("REMOVE_ME", "1"),
			("KEEP", "1"),
		),
		stdout_normalizer=sort_lines,
		expected_stdout=expected_unset_output,
	),
	SourceCase(
		case_id="exit",
		name="exit returns provided status",
		source_file=BUILTINS_DIR / "ft_exit.c",
		mode="exit",
		args=("exit", "7"),
		# like bash, "exit" is only echoed on an interactive terminal, and on stderr
		expected_stdout="",
		expected_returncode=7,
		last_exit_status=13,
	),
]


def _selected_case_list() -> list[SourceCase]:
	if REQUESTED_FILE is None:
		return ALL_CASES
	requested = REQUESTED_FILE.resolve()
	for case in ALL_CASES:
		if case.source_file.resolve() == requested:
			return [case]
	raise SystemExit(
		f"No singular-file test is registered for {requested}.\n"
		f"Supported files: {', '.join(str(case.source_file.relative_to(TARGET_ROOT)) for case in ALL_CASES)}"
	)


CASES = _selected_case_list()


@pytest.fixture(scope="session", autouse=True)
def build_libft_archive() -> None:
	ensure_libft_built()


@pytest.mark.parametrize("case", [pytest.param(case, id=case.case_id) for case in CASES])
def test_source_file(case: SourceCase, tmp_path: Path) -> None:
	assert_source_case_matches(case, tmp_path)
