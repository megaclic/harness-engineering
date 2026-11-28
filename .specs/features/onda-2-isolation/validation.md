# T8/T9 Hosted Runner Qualification Validation

**Verdict**: PASS
**Date**: 2026-11-28
**Requirements**: `.specs/features/onda-2-isolation/tasks.md` and `docs/qualificacao-github.md`
**Diff range**: `6249170..a297128`
**Verifier**: independent sub-agent (author != verifier)

The Windows and Linux hosted qualifications passed, their downloaded evidence and hashes are consistent, and the regression suite kills all three targeted policy/evidence mutations.

## Task Completion

| Task | Status | Verification |
| --- | --- | --- |
| Select hosted runners and exclude local virtualization | PASS | `.github/workflows/runner-qualification.yml:22` and `:62` use fixed hosted images; `docs/qualificacao-github.md:19` excludes local/nested virtualization. |
| T8 Windows qualification | PASS | Run 46199031812 attempt 2 succeeded; `.specs/features/onda-2-isolation/qualification-run.json:22`–`:30`. |
| T9 Linux qualification | PASS | Run 46199031812 attempt 2 succeeded; `.specs/features/onda-2-isolation/qualification-run.json:32`–`:40`. |

## Requirements-Anchored Check

| Criterion | Required outcome | `file:line` + assertion/evidence | Result |
| --- | --- | --- | --- |
| Use GitHub-hosted runners only | Windows and Linux jobs use fixed hosted images; no self-hosted/local backend | `.github/workflows/runner-qualification.yml:22` - `runs-on: windows-2025`; `:62` - `runs-on: ubuntu-24.04`; `tests/offline/test_github_qualification.py:36` and `:44` - `assertFalse(policy["selfHostedRunnerReferenced"])` | PASS |
| Fix evaluated images and commit | T8 uses `windows-2025`, T9 uses `ubuntu-24.04`, and checkout equals `GITHUB_SHA` | `tests/offline/test_github_qualification.py:32` - `assertEqual(..., "windows-2025")`; `:40` - `assertEqual(..., "ubuntu-24.04")`; `:85` - `assertRaisesRegex(..., "does not match")`; `.specs/features/onda-2-isolation/qualification-run.json:6`–`:13` | PASS |
| No repository secrets; read-only token; checkout credentials not persisted | `contents: read`, no secret/token expression, no persisted checkout credential, and runtime rejects an injected `GITHUB_TOKEN` | `.github/workflows/runner-qualification.yml:12`–`:13`, `:28`, `:68`; `tests/offline/test_github_qualification.py:33`–`:36`, `:41`–`:44`, `:51`, `:54`, and `:77`–`:80` | PASS |
| Record exact stdout/stderr capture | Exit 0 and byte-exact platform-native stream hashes | `tests/offline/test_github_qualification.py:106`–`:109`; hosted result at `.specs/features/onda-2-isolation/qualification-run.json:52` | PASS |
| Terminate parent and child | Both processes are gone and tree command exits 0 | `tests/offline/test_github_qualification.py:113`–`:116`; hosted results at `.specs/features/onda-2-isolation/qualification-run.json:53`–`:54` | PASS |
| Recover after termination | A subsequent command exits 0 with expected output | `tests/offline/test_github_qualification.py:121`–`:122`; hosted result at `.specs/features/onda-2-isolation/qualification-run.json:55` | PASS |
| Evidence is fail-closed and hashed | Missing GitHub context writes FAIL evidence; JSON and sidecar hashes match | `tests/offline/test_github_qualification.py:140`–`:143`; `:128`–`:129`; T8/T9 evidence hashes at `.specs/features/onda-2-isolation/qualification-run.json:28` and `:38` | PASS |
| Qualification cannot publish or approve critical changes | Workflow contains qualification and artifact upload only; publication remains separate | `docs/qualificacao-github.md:16`–`:17`; `.github/workflows/runner-qualification.yml:1`–`:98` contains no release, deployment, merge, or approval step | PASS |

**Status**: 8/8 criteria matched the documented outcomes.

**Spec precision**: the feature has no `spec.md` and no explicit Gate Check Commands section. This validation treats the checked task criteria and `docs/qualificacao-github.md` as the approved requirements; their expected outcomes are precise for the checks above.

## Hosted Evidence Verification

- GitHub run `46199031812`, attempt 2, concluded success with two successful jobs.
- Evaluated merge commit `9d19a6d639a4fa76a931663e483b60b470fbf7a6` has parents `50fcca4ac34eafc4037ce5b53d855f8eb1a8b9ff` and branch head `69246da9309dc72923b18bf3f457279931a2d9ed`, matching `.specs/features/onda-2-isolation/qualification-run.json:5`–`:10`.
- T8 evidence SHA-256 `fca750ab2f43c7ffd33ca1587a64e105af67ec5d07405f73124e47674e85aa98` matches its downloaded JSON and sidecar.
- T9 evidence SHA-256 `b775cc8ce0a642fc3ff39fe01f0c1ebff79eae0a60dd1ac7518db265fb98e8cb` matches its downloaded JSON and sidecar.
- Both evidence files report `contents: read`, no repository-secret reference, no self-hosted runner, no persisted checkout credential, matching `.specs/features/onda-2-isolation/qualification-run.json:43`–`:48`.
- Commit `a297128` adds only the negative regression test. Workflow and sensor behavior are unchanged from the successful hosted run.

## Gate Check

- **Focused command**: `python -B -W error::ResourceWarning -m unittest tests.offline.test_github_qualification`
- **Focused result**: 12 passed, 0 failed, 0 skipped.
- **Full command**: `python -B -W error::ResourceWarning -m unittest discover -s tests/offline`
- **Full result**: 80 passed, 0 failed, 0 skipped.
- **Before feature**: 68 tests.
- **After feature**: 80 tests.
- **Delta**: +12 tests.
- The fail-closed test intentionally writes a FAIL JSON message to stderr while passing its assertions; this is not a test failure.

## Discrimination Sensor

All mutations ran in managed worktree `isolation-verifier-r2`. The real-tree baseline contained only this untracked validation report and was unchanged after the sensor; HEAD remained `a297128`.

| Mutation | Location | Behavioral fault | Result |
| --- | --- | --- | --- |
| M1 | `.github/workflows/runner-qualification.yml:13` | Changed `contents: read` to `contents: write` | KILLED - Windows and Linux policy tests failed. |
| M2 | `harness/control/github_qualification.py:118` | Disabled rejection of `GITHUB_TOKEN` in the command environment | KILLED - `test_runner_context_rejects_injected_github_token` failed at `tests/offline/test_github_qualification.py:77`. |
| M3 | `harness/control/github_qualification.py:241` | Replaced the evidence SHA-256 with 64 zeroes | KILLED - sidecar/hash assertion failed at `tests/offline/test_github_qualification.py:128`. |

**Sensor depth**: lightweight, 3 targeted mutations.
**Result**: 3/3 killed - PASS.

## Test Necessity and Code Quality

The 12 feature tests map to hosted-image policy, secret/self-hosted rejection, local fail-closed behavior, injected-token rejection, commit binding, isolation metadata, byte-exact capture, tree termination, recovery, evidence hashing, and persisted failure evidence. No unrelated test was identified.

| Principle | Status |
| --- | --- |
| Minimum and surgical implementation | PASS |
| No local virtualization or self-hosted fallback | PASS |
| Actions and images fixed | PASS |
| Evidence-or-zero traceability | PASS |
| Tests detect targeted high-risk policy/evidence regressions | PASS |
| Documented guidelines | PASS - `AGENTS.md`, `docs/qualificacao-github.md`, and task criteria followed |

## Edge Cases

- Missing GitHub runner context fails closed: `tests/offline/test_github_qualification.py:57`–`:60`.
- Injected `GITHUB_TOKEN` is rejected: `tests/offline/test_github_qualification.py:62`–`:80`.
- Secret references and self-hosted labels are rejected: `tests/offline/test_github_qualification.py:46`–`:54`.
- Mismatched checkout commit is rejected: `tests/offline/test_github_qualification.py:82`–`:86`.
- Missing evidence artifact fails the workflow: `.github/workflows/runner-qualification.yml:57` and `:97`.

## Summary

**Overall**: READY

- Requirements matched: 8/8.
- Hosted jobs: 2/2 passed.
- Gate: 80/80 passed.
- Sensor: 3/3 mutations killed.
- Ranked gaps: none.
