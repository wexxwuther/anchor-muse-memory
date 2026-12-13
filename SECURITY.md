# Security

Version: 1.0
Status: CURRENT

This page says exactly what Anchor's files do on your machine, so you can decide whether to run them.

## What Anchor is

Anchor is a set of Markdown documents plus a few small Python scripts that check a memory folder. Nothing in it installs itself, starts itself, or runs in the background.

## Nothing runs when you download it

- No install step runs code. There is no `setup.py`, `pyproject.toml`, `.pth` file, Makefile, shell script, or package build hook.
- No CI workflows. There is no `.github` folder.
- No git hooks ship with the repo. A clone gets only git's own inactive `*.sample` hook files.
- No file is marked executable. You run a script only by typing `python3 <script>`.
- No third-party packages. Every script uses the Python standard library only.
- No hidden or control characters in any file, and every file is plain UTF-8.

## What the scripts never do

None of the scripts:
- opens a network connection or downloads anything
- reads environment variables, your home folder, or any path you did not pass in
- deletes or overwrites a file
- uses `eval`, `exec`, `pickle`, `ctypes`, or a shell
- runs any program other than Python itself, and then only on Anchor's own check scripts

## What each script reads, writes and runs

| Script | Reads | Writes | Runs |
|---|---|---|---|
| `checks/check_entry_point.py` | root `.md` files of the folder you name | nothing | nothing |
| `checks/check_version_stamps.py` | root `.md` files of the folder you name | nothing | nothing |
| `checks/check_startup_cap.py` | the startup list and source file you name | nothing | nothing |
| `checks/check_now.py` | the `NOW.md` file you name | nothing | nothing |
| `checks/check_provenance.py` | the files you name, or every `.md` under a folder you name | nothing | nothing |
| `checks/check_one_home.py` | the files you name, or every `.md` under a folder you name | nothing | nothing |
| `checks/check_receipts.py` | the files you name; with `--out-dir`, also each output file a receipt names, to hash it | nothing | nothing |
| `checks/check_runs.py` | the run history and jobs files you name | nothing | nothing |
| `checks/scrub_check.py` | every file under the folder you name, and the denylist file you name | nothing | nothing |
| `checks/filter_private.py` | the file you name, or standard input | standard output only | nothing |
| `checks/log_failure.py` | nothing | appends one line to the log file you name, creating it if missing | nothing |
| `checks/log_run.py` | nothing | appends one line to the log file you name, creating it if missing | nothing |
| `checks/self_test.py` | the sample folder you name (default `sample_data`) and `checks/fixtures` | test files in a temporary folder that is removed when it ends | the check scripts beside it in `checks`, with the same Python |
| `checks/anchor_status.py` | the tree, denylist and memory folder you name | nothing | the check scripts inside the tree you name, with the same Python |
| `benchmark/run_benchmark.py` | the tree you name, `benchmark/cases`, `checks/fixtures` | test files in a temporary folder that is removed when it ends | the check scripts inside the tree you name, with the same Python |

## Two things to know

- `check_receipts.py --out-dir` opens whatever output path a receipt line names, including an absolute path or one that goes up with `..`, so it can hash the file. It only reads the file and prints whether the hash matches. It never prints the file's contents. Run it only on receipt files you trust.
- `log_failure.py` and `log_run.py` append to whatever path you give them. Point them at a log in your own memory folder.
- `anchor_status.py` and `run_benchmark.py` run the check scripts found inside the tree you point them at. Point them only at a copy of Anchor you trust.

## Private values stay out of the repo

The release scrub (`checks/scrub_check.py`) reads its denylist from a private file you keep outside the tree. No denylist with real names ships. Run the scrub before every release, as `06-FINDINGS-AND-REBUILDS.md` says.

## How this page was checked

Every claim above was checked against the 1.2.0 tree. It was read line by line, with a search for network, process, eval, delete, environment and home-folder calls. The file list, git file modes and character set were checked, and every script was syntax-checked. The self-test and benchmark were run in a clean copy. If a later change makes this page wrong, the release is not ready.

## Reporting a problem

Open an issue on the repository. Do not put private data in the issue.
