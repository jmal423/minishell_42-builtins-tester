from __future__ import annotations

import os
from pathlib import Path

TESTER_ROOT = Path(__file__).resolve().parents[1]


def identity(text: str) -> str:
	return text


def sort_lines(text: str) -> str:
	lines = [line for line in text.splitlines() if line]
	if not lines:
		return ""
	ending = "\n" if text.endswith("\n") else ""
	return "\n".join(sorted(lines)) + ending


def _missing_required(candidate: Path) -> list[str]:
	required_paths = [
		candidate / "include" / "minishell_builtins.h",
		candidate / "src" / "builtins",
		candidate / "libft" / "Makefile",
	]
	return [str(path) for path in required_paths if not path.exists()]


def _resolve_target_root() -> Path:
	raw_path = os.environ.get("TARGET_DIR")
	if raw_path:
		candidate = Path(raw_path).expanduser()
		if not candidate.is_absolute():
			candidate = (TESTER_ROOT / candidate).resolve()
		else:
			candidate = candidate.resolve()
		missing = _missing_required(candidate)
		if missing:
			raise SystemExit(
				"Invalid TARGET_DIR for builtins-tester.\n"
				f"Resolved path: {candidate}\n"
				f"Missing required files/dirs: {', '.join(missing)}\n"
				"Set TARGET_DIR to your minishell repository path."
			)
		return candidate

	# Default behavior for common layouts:
	# 1) sibling repos:   parent/minishell_42 + parent/builtins-tester
	# 2) nested folder:   minishell_42/builtins-tester
	candidates = [
		(TESTER_ROOT.parent / "minishell_42").resolve(),
		TESTER_ROOT.parent.resolve(),
	]
	for candidate in candidates:
		if not _missing_required(candidate):
			return candidate

	raise SystemExit(
		"Could not auto-detect the minishell repository for builtins-tester.\n"
		f"Tried: {', '.join(str(path) for path in candidates)}\n"
		"Set TARGET_DIR to your minishell repository path."
	)


TARGET_ROOT = _resolve_target_root()
BUILTINS_DIR = TARGET_ROOT / "src" / "builtins"
LIBFT_DIR = TARGET_ROOT / "libft"
LIBFT_ARCHIVE = LIBFT_DIR / "libft.a"
ROOT_INCLUDE = TARGET_ROOT / "include"
LIBFT_INCLUDE = LIBFT_DIR / "include"
