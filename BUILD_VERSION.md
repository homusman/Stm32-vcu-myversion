# Firmware revision identity

Firmware built with the repository Makefile displays a prerelease suffix on
the existing version label, for example `2.40A-git.g012345abcdef`.
The 12-character (or longer if needed for uniqueness) Git SHA is read at build
time from the checked-out commit. Uncommitted tracked changes add `-dirty`.
The numeric version parameter remains 4 for protocol compatibility.

The Makefile runs `scripts/generate_git_version.py` on every invocation and
force-includes the generated `obj/git_version.h` in firmware compilation.
The header's timestamp changes only when the identity changes, so a new commit
refreshes incremental builds while repeated unchanged builds avoid rebuilding
every object. The generated header is ignored by Git.

Python 3 and Git are required for identified builds. If your Python executable
is named `python`, use `make PYTHON=python`. Missing Git metadata (for example,
a source archive) or an alternative build path without the generated header
displays `2.40A-git.unversioned`; it never claims to be an identified release.
Alternative firmware build paths must generate and include the same header.
No hash is manually hardcoded, so future firmware changes inherit this behavior.

The suffix identifies the checked-out source commit, including a merge commit
when building GitHub's PR merge checkout. `-dirty` does not uniquely identify
the uncommitted edits; commit changes before building a traceable binary.

Run `python tests/version_test.py` to verify clean/dirty identities, staged
changes, missing metadata, unchanged timestamps, new-commit refresh, and the
actual C++ version label. The checks run alongside torque regressions in CI.
