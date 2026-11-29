"""Read-only Git queries used by the orchestrator and the sensors."""
import hashlib
import os
import re
import subprocess
from pathlib import Path

STATE_DIR = ".harness/state"


class GitError(RuntimeError):
    """Git could not answer a query the workflow depends on."""


def git(repo, *args, check=True, binary=False):
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=False)
    if check and result.returncode != 0:
        raise GitError(f"git {' '.join(args)}: {result.stderr.decode('utf-8', 'replace').strip()}")
    return result if binary else result.stdout.decode("utf-8").strip()


def root(path):
    return Path(git(path, "rev-parse", "--show-toplevel"))


def head(repo):
    return git(repo, "rev-parse", "HEAD")


def _internal(path):
    return path == STATE_DIR or path.startswith(STATE_DIR + "/")


def _paths(output):
    return [line for line in output.split("\0") if line]


def is_clean(repo):
    return not [line for line in git(repo, "status", "--porcelain", "-z").split("\0")
                if line and not _internal(line[3:])]


def changed_paths(repo, baseline):
    """Paths that differ between the baseline commit and the working tree, plus untracked files."""
    diff = _paths(git(repo, "diff", "--name-only", "--no-renames", "-z", baseline))
    untracked = _paths(git(repo, "ls-files", "--others", "--exclude-standard", "-z"))
    return sorted({p for p in diff + untracked if not _internal(p)})


def exists_at(repo, commit, path):
    return git(repo, "cat-file", "-e", f"{commit}:{path}", check=False, binary=True).returncode == 0


def read_at(repo, commit, path):
    return git(repo, "show", f"{commit}:{path}", binary=True).stdout.decode("utf-8", "replace")


def is_ancestor(repo, ancestor, descendant):
    return git(repo, "merge-base", "--is-ancestor", ancestor, descendant,
               check=False, binary=True).returncode == 0


def pending_operation(repo):
    git_dir = Path(git(repo, "rev-parse", "--absolute-git-dir"))
    for name in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply"):
        if (git_dir / name).exists():
            return name
    return None


def inventory(repo):
    """Working-tree entries (tracked and untracked, not ignored) with SHA-256 of their bytes."""
    modes = {}
    for line in _paths(git(repo, "ls-files", "-s", "-z")):
        meta, path = line.split("\t", 1)
        modes[path] = meta.split()[0]
    paths = set(modes) | set(_paths(git(repo, "ls-files", "--others", "--exclude-standard", "-z")))
    entries = []
    for path in sorted(p for p in paths if not _internal(p)):
        full = Path(repo) / path
        if full.is_symlink():
            data, mode = os.readlink(full).encode("utf-8"), "120000"
        elif full.is_file():
            data = full.read_bytes()
            mode = modes.get(path) or ("100755" if os.access(full, os.X_OK) and os.name != "nt" else "100644")
            mode = mode if mode in ("100644", "100755") else "100644"
        else:
            continue
        entries.append({"path": path, "mode": mode, "sha256": hashlib.sha256(data).hexdigest()})
    return entries


def glob_regex(pattern):
    """Translate a project glob: ** crosses directories, * and ? stay inside one segment."""
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif pattern[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return re.compile(out + r"\Z")


def matches(path, patterns):
    return any(glob_regex(p).match(path) for p in patterns)
