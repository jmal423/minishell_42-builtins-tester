# builtins-tester

Automated tests for the seven builtins of 42's minishell: `echo`, `cd`, `pwd`, `export`, `env`, `unset` and `exit`.

Each builtin is compiled on its own and run in a temporary directory. The test compares `stdout`, `stderr` and the exit status with what is expected, and shows a diff when they differ.

![All seven builtin tests passing](docs/results.png)

Requires Python 3, `make` and a C compiler on Linux or macOS.

It is designed to run from its own repository folder and auto-detect the minishell repository.

## Expected clone layout

```text
parent/
├── minishell_42/
└── builtins-tester/
```

From `parent/builtins-tester`, it auto-detects `../minishell_42`.
If you keep it nested inside the minishell repository (`minishell_42/builtins-tester`), it auto-detects the parent repo.

## Quick start

```sh
cd builtins-tester
make test-builtins
```

This runs all registered builtin source tests:

- `src/builtins/ft_echo.c`
- `src/builtins/ft_cd.c`
- `src/builtins/ft_pwd.c`
- `src/builtins/ft_export.c`
- `src/builtins/ft_env.c`
- `src/builtins/ft_unset.c`
- `src/builtins/ft_exit.c`

## Run one builtin only

```sh
make test-file FILE=src/builtins/ft_export.c
```

## Use a different minishell repository path

```sh
make test-builtins TARGET_DIR=/absolute/path/to/minishell_42
```

`TARGET_DIR` can be absolute or relative to the `builtins-tester` folder.

## Collect tests without running

```sh
make test-collect
```

or for one file:

```sh
make test-collect FILE=src/builtins/ft_cd.c
```

## Notes

- The tester compiles builtin source files directly with a generated C runner.
- It builds the target repository `libft` automatically before running tests.
- The target repository is not modified by this tester.
