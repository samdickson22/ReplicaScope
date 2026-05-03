# Hook — on .kiro/specs change, regenerate tests

**Trigger**: `git diff --name-only HEAD~1 HEAD | grep '^.kiro/specs/'` non-empty.

**Action**:
1. Re-read the changed spec(s).
2. For any new "Acceptance" bullet, ensure a corresponding test
   exists under `tests/unit/` or `tests/e2e/`.
3. If a test is missing, scaffold one (status: `xfail`) and open a
   tracking note in `progress.txt`.

This keeps spec drift visible — a spec change without a test change
becomes a loud failure, not a silent rot.
