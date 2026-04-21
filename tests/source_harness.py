from __future__ import annotations

import difflib
import os
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from tests.common import LIBFT_ARCHIVE, LIBFT_DIR, LIBFT_INCLUDE, ROOT_INCLUDE, TARGET_ROOT, identity

CC = os.environ.get("CC", "cc")
COMPAT_HEADER_NAME = "builtin_test_compat.h"

Normalizer = Callable[[str], str]
SetupHook = Callable[[Path], None]
ExpectedText = str | Callable[[Path], str]


def _decode(blob: bytes) -> str:
	return blob.decode("utf-8", errors="replace")


def c_string_literal(value: str) -> str:
	escaped = (
		value.replace("\\", "\\\\")
		.replace("\"", "\\\"")
		.replace("\n", "\\n")
		.replace("\r", "\\r")
		.replace("\t", "\\t")
	)
	return f'"{escaped}"'


def render_diff(label: str, expected: str, actual: str) -> str:
	diff = "".join(
		difflib.unified_diff(
			expected.splitlines(keepends=True),
			actual.splitlines(keepends=True),
			fromfile=f"expected {label}",
			tofile=f"actual {label}",
		)
	)
	if diff:
		return diff
	return f"{label} differs, but no diff could be rendered.\nexpected: {expected!r}\nactual: {actual!r}"


def resolve_expected_text(value: ExpectedText, workdir: Path) -> str:
	if callable(value):
		return value(workdir)
	return value


COMPAT_HELPERS = (
	"int ft_strcmp(const char *s1, const char *s2)\n"
	"{\n"
	"\twhile (*s1 && *s1 == *s2)\n"
	"\t{\n"
	"\t\ts1++;\n"
	"\t\ts2++;\n"
	"\t}\n"
	"\treturn ((unsigned char)*s1 - (unsigned char)*s2);\n"
	"}\n"
	"\n"
	"int ft_putstr_fd(char *s, int fd)\n"
	"{\n"
	"\tsize_t len;\n"
	"\n"
	"\tif (!s)\n"
	"\t\treturn (0);\n"
	"\tlen = 0;\n"
	"\twhile (s[len])\n"
	"\t\tlen++;\n"
	"\tif (len)\n"
	"\t\twrite(fd, s, len);\n"
	"\treturn (0);\n"
	"}\n"
	"\n"
	"void ft_free_all(void)\n"
	"{\n"
	"}\n"
)


def build_compat_header(build_dir: Path) -> Path:
	header = build_dir / COMPAT_HEADER_NAME
	header.write_text(
		"#ifndef BUILTIN_TEST_COMPAT_H\n"
		"# define BUILTIN_TEST_COMPAT_H\n"
		"\n"
		"# include <stdio.h>\n"
		"# include <stddef.h>\n"
		"# include <unistd.h>\n"
		"\n"
		"int ft_strcmp(const char *s1, const char *s2);\n"
		"int ft_putstr_fd(char *s, int fd);\n"
		"void ft_free_all(void);\n"
		"\n"
		"#endif\n",
		encoding="utf-8",
	)
	return header


@dataclass(frozen=True)
class SourceCase:
	case_id: str
	name: str
	source_file: Path
	mode: str
	args: tuple[str, ...]
	initial_env: tuple[tuple[str, ExpectedText], ...] = ()
	extra_sources: tuple[Path, ...] = ()
	stdout_normalizer: Normalizer = identity
	stderr_normalizer: Normalizer = identity
	setup: SetupHook | None = None
	expected_stdout: ExpectedText = ""
	expected_stderr: ExpectedText = ""
	expected_returncode: int = 0
	last_exit_status: int = 0


def ensure_libft_built() -> None:
	completed = subprocess.run(
		["make", "--no-print-directory"],
		cwd=str(LIBFT_DIR),
		capture_output=True,
		check=False,
	)
	if completed.returncode != 0:
		raise AssertionError(
			"failed to build libft\n"
			f"command: make --no-print-directory (cwd={LIBFT_DIR})\n"
			f"stdout:\n{_decode(completed.stdout)}\n"
			f"stderr:\n{_decode(completed.stderr)}"
		)


def _env_helpers(case: SourceCase) -> str:
	if case.mode not in {"env", "cd", "export", "unset"} and not case.initial_env:
		return ""

	return (
		"static t_env *create_env_node(char *key, char *value)\n"
		"{\n"
		"\tt_env *node;\n"
		"\n"
		"\tnode = (t_env *)ft_calloc(1, sizeof(t_env));\n"
		"\tif (!node)\n"
		"\t\treturn (NULL);\n"
		"\tnode->key = ft_strdup(key);\n"
		"\tnode->value = ft_strdup(value);\n"
		"\tif (!node->key || !node->value)\n"
		"\t{\n"
		"\t\tfree(node->key);\n"
		"\t\tfree(node->value);\n"
		"\t\tfree(node);\n"
		"\t\treturn (NULL);\n"
		"\t}\n"
		"\treturn (node);\n"
		"}\n"
		"\n"
		"static int append_env(t_env **env, char *key, char *value)\n"
		"{\n"
		"\tt_env *node;\n"
		"\tt_env *tail;\n"
		"\n"
		"\tif (!env)\n"
		"\t\treturn (1);\n"
		"\tnode = create_env_node(key, value);\n"
		"\tif (!node)\n"
		"\t\treturn (1);\n"
		"\tif (!*env)\n"
		"\t{\n"
		"\t\t*env = node;\n"
		"\t\treturn (0);\n"
		"\t}\n"
		"\ttail = *env;\n"
		"\twhile (tail->next)\n"
		"\t\ttail = tail->next;\n"
		"\ttail->next = node;\n"
		"\tnode->prev = tail;\n"
		"\treturn (0);\n"
		"}\n"
	)


def _print_env_helper(case: SourceCase) -> str:
	if case.mode not in {"cd", "export", "unset"}:
		return ""

	return (
		"static void print_env(t_env *env)\n"
		"{\n"
		"\twhile (env)\n"
		"\t{\n"
		"\t\tif (env->key && env->value)\n"
		"\t\t\tprintf(\"%s=%s\\n\", env->key, env->value);\n"
		"\t\tenv = env->next;\n"
		"\t}\n"
		"}\n"
	)


def _main_body(case: SourceCase, env_pairs: tuple[tuple[str, str], ...]) -> str:
	args_literal = ", ".join(c_string_literal(arg) for arg in case.args)
	args_array = f"{{ {args_literal}, NULL }}" if args_literal else "{ NULL }"

	lines = [
		"int main(void)",
		"{",
		f"\tchar *args[] = {args_array};",
	]

	needs_env = bool(env_pairs) or case.mode in {"env", "cd", "export", "unset"}
	if needs_env:
		lines.append("\tt_env *env;")
	if case.mode in {"cd", "export", "unset"}:
		lines.append("\tint status;")

	lines.append("")

	if needs_env:
		lines.append("\tenv = NULL;")
		for key, value in env_pairs:
			lines.append(f"\tif (append_env(&env, {c_string_literal(key)}, {c_string_literal(value)}))")
			lines.append("\t\treturn (1);")

	if case.mode == "echo":
		lines.append("\tft_echo(args);")
		lines.append("\treturn (0);")
	elif case.mode == "pwd":
		lines.append("\treturn (ft_pwd(args));")
	elif case.mode == "env":
		lines.append("\treturn (ft_env(args, env));")
	elif case.mode == "export":
		lines.append("\tstatus = ft_export(args, &env);")
		lines.append("\tprint_env(env);")
		lines.append("\treturn (status);")
	elif case.mode == "cd":
		lines.append("\tstatus = ft_cd(args, &env);")
		lines.append("\tprint_env(env);")
		lines.append("\treturn (status);")
	elif case.mode == "unset":
		lines.append("\tstatus = ft_unset(args, &env);")
		lines.append("\tprint_env(env);")
		lines.append("\treturn (status);")
	elif case.mode == "exit":
		lines.append(f"\tft_exit(args, {case.last_exit_status});")
		lines.append("\treturn (0);")
	else:
		raise ValueError(f"unsupported builtin mode: {case.mode}")

	lines.append("}")
	return "\n".join(lines) + "\n"


def build_runner_source(case: SourceCase, env_pairs: tuple[tuple[str, str], ...]) -> str:
	parts = [
		COMPAT_HELPERS,
		'#include "minishell_builtins.h"',
		"#include <stdio.h>",
		"#include <stdlib.h>",
		"#include <unistd.h>",
	]
	env_helpers = _env_helpers(case)
	if env_helpers:
		parts.append(env_helpers)
	print_env_helper = _print_env_helper(case)
	if print_env_helper:
		parts.append(print_env_helper)
	parts.append(_main_body(case, env_pairs))
	return "\n".join(parts)


def compile_runner(case: SourceCase, workdir: Path, env_pairs: tuple[tuple[str, str], ...]) -> Path:
	ensure_libft_built()
	build_dir = workdir / case.case_id
	build_dir.mkdir(parents=True, exist_ok=True)
	compat_header = build_compat_header(build_dir)
	runner_source = build_dir / "runner.c"
	runner_binary = build_dir / "runner.out"
	runner_source.write_text(build_runner_source(case, env_pairs), encoding="utf-8")

	command = [
		CC,
		"-Wall",
		"-Wextra",
		"-Werror",
		"-std=c11",
		"-include",
		str(compat_header),
		"-I",
		str(ROOT_INCLUDE),
		"-I",
		str(LIBFT_INCLUDE),
		str(runner_source),
	]
	command.extend(str(path) for path in (case.source_file, *case.extra_sources))
	command.append(str(LIBFT_ARCHIVE))
	command.extend(["-o", str(runner_binary)])

	completed = subprocess.run(command, cwd=str(TARGET_ROOT), capture_output=True, check=False)
	if completed.returncode != 0:
		raise AssertionError(
			f"failed to compile {case.name}\n"
			f"command: {' '.join(command)}\n"
			f"stdout:\n{_decode(completed.stdout)}\n"
			f"stderr:\n{_decode(completed.stderr)}"
		)
	return runner_binary


def run_binary(binary: Path, workdir: Path) -> tuple[str, str, int]:
	completed = subprocess.run(
		[str(binary)],
		cwd=str(workdir),
		capture_output=True,
		check=False,
	)
	return _decode(completed.stdout), _decode(completed.stderr), completed.returncode


def assert_source_case_matches(case: SourceCase, workdir: Path) -> None:
	if case.setup is not None:
		case.setup(workdir)
	env_pairs = tuple((key, resolve_expected_text(value, workdir)) for key, value in case.initial_env)
	binary = compile_runner(case, workdir, env_pairs)
	stdout, stderr, returncode = run_binary(binary, workdir)
	expected_stdout = resolve_expected_text(case.expected_stdout, workdir)
	expected_stderr = resolve_expected_text(case.expected_stderr, workdir)
	normalized_expected_stdout = case.stdout_normalizer(expected_stdout)
	normalized_expected_stderr = case.stderr_normalizer(expected_stderr)
	normalized_stdout = case.stdout_normalizer(stdout)
	normalized_stderr = case.stderr_normalizer(stderr)

	issues: list[str] = []
	if normalized_stdout != normalized_expected_stdout:
		issues.append("stdout mismatch:\n" + render_diff("stdout", normalized_expected_stdout, normalized_stdout))
	if normalized_stderr != normalized_expected_stderr:
		issues.append("stderr mismatch:\n" + render_diff("stderr", normalized_expected_stderr, normalized_stderr))
	if returncode != case.expected_returncode:
		issues.append(
			"exit code mismatch:\n"
			f"  expected: {case.expected_returncode}\n"
			f"  actual: {returncode}"
		)
	if issues:
		raise AssertionError(
			f"{case.name} failed\n"
			f"target root: {TARGET_ROOT}\n"
			f"source: {case.source_file}\n"
			f"workdir: {workdir}\n"
			f"args: {' '.join(case.args)}\n\n"
			+ "\n\n".join(issues)
		)
