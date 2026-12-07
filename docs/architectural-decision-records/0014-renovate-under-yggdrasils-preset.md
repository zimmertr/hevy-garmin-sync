# 0014. Renovate keeps dependencies current, under yggdrasil's shared preset

- Status: Accepted. Supersedes 0002 in part
- Date: 2026-11-11
- Decider: TJ, 2026-11-11, on zimmertr/yggdrasil#40: "I am tempted to switch everything and just define it in yggdrasil and import it into the child repos", then "I agree, lets do it." On the wait: "Lets make sure everything has at least a 1-week cooldown then."
- Issues and PRs: zimmertr/yggdrasil#40, zimmertr/yggdrasil#90

## Context

[0002](0002-ci-on-yggdrasil-modules.md) had Dependabot open the update PRs, with yggdrasil's `auto-merge` module arming a merge on each patch and minor. Dependabot recompiled the two hashed locks itself. TJ then moved every repo to Renovate, with the rules they share written once in yggdrasil's `defaults/renovate.json` (its record 0056).

## Decision

- `.github/renovate.json` extends `github>zimmertr/yggdrasil//defaults/renovate`. The preset holds the seven-day wait, the rule that everything below a major merges itself, and the rule that yggdrasil's own modules don't wait.
- Renovate's `pip-compile` manager reads `requirements.txt` and `requirements-dev.txt`. It takes the command from each lock's header, bumps the pin in the `.in` file and recompiles every lock that depends on it. `pip_requirements` is off, so nothing bumps a lock's pin without its hashes.
- The manager's `lockFileMaintenance` is off (TJ, 2026-11-11). It would open a PR that moves every indirect pin to its newest release at once, with no seven-day wait.
- `make lock` pins pip-tools 7.6.2, and both locks are recompiled with it.
- `ghcr.io/zimmertr/hevy-garmin-sync` is off, so the version in `compose.yaml` moves by hand with the README's.
- A Python minor moves in one PR, the `Python` group, and still waits for TJ (TJ, 2026-11-13: "I will never update anything by hand"). Two regex rules read the versions no Renovate manager does: `python_version` in `mypy.ini`, and the Python in each lock's header, which is the one Renovate recompiles that lock under. The `Makefile`'s images move through the preset's Makefile rule (yggdrasil record 0060).
- A third regex rule reads each row of `NOTICES.md`'s table of what the image bundles, as a PyPI package under the name `requirements.in` pins it by, so a direct pin and its row move in one PR (TJ, 2026-12-07).
- `.github/dependabot.yml` and `dependabot-auto-merge.yml` are gone. Dependabot's alerts and security updates stay on.

## Evidence

- 2026-11-11: Renovate's `pip-compile` manager refuses a header option it doesn't know (`Option --no-index not supported (yet)`, in its `common.ts`). Both locks carried `--no-index`. In `python:3.14-slim`, pip-tools 7.5.3 with click 8.5.1 wrote it; pip-tools 7.6.2 with pip 26.3 didn't, and the rest of each lock came out the same, byte for byte.
- 2026-11-11: Renovate 44.221.6, run against this repo in its own image with `--platform=local`, listed `requirements.in` with the lock files `requirements.txt` and `requirements-dev.txt`, and `requirements-dev.in` with `requirements-dev.txt`. It held ruff 0.17.4, six days old, as pending. That run looks updates up and opens nothing, so a recompiled lock from Renovate itself is still unseen.
- The same run proposed `compose.yaml`'s image from 0.3.0 to 0.8.3 as a minor, which would merge itself.
- 2026-11-13: Renovate 44.200.0's full dry run, over a copy with every Python pin set back to 3.14, put nine updates to 3.15 on one branch, `renovate/python`: the `Dockerfile`, four `setup-python` versions in three workflows, the `Makefile`, `mypy.ini` and both lock headers. In a local run, the `setup-python` versions are looked up only with `GITHUB_COM_TOKEN` set.
- 2026-12-07: PR #130, garminconnect 0.3.20 to 0.3.21, was the first move of a direct pin since `NOTICES.md` got its table. Renovate changed `requirements.in` and both locks, `test_the_table_matches_requirements_in` failed, and the PR sat with its merge armed. With the rule merged, Renovate's next run added the row's edit in `NOTICES.md` to that PR, on the pin's own branch, and it passed and merged itself.

## Alternatives rejected

- Keeping Dependabot for the pip locks alone: two bots and two sets of rules, and the auto-merge module with its `AUTO_MERGE_PAT` kept alive for one ecosystem.
- Moving the locks to `uv pip compile`: a change of tool for the image and the tests, when the newer pip-tools already writes a header Renovate reads.
- Letting Renovate bump `compose.yaml`: every release would open a PR that merges itself and releases again.

## Consequences

- A pin in `requirements.in` moves both locks in one PR. `test_the_dev_lock_installs_what_the_image_installs` fails a PR that moves only one.
- A row in `NOTICES.md` that Renovate's rule can't read, or reads under another name, fails `test_renovate_moves_every_row_with_its_pin`.
- A lock compiled with an older pip-tools gets `--no-index` back, and `test_renovate_can_read_each_locks_header` fails it.
- A Renovate merge is a release that deploys, as a Dependabot merge was ([0005](0005-releases-deploy-through-the-live-folder.md)).
- The `AUTO_MERGE_PAT` secret is unused.
- The Python group's PR changes each lock's header but none of its pins. Its checks build and test on the new Python, and the locks are recompiled under it the next time a pin in them moves.
