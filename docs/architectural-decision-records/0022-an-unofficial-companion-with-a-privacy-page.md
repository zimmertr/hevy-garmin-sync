# 0022. The README says the app is an unofficial companion for Hevy, and a privacy page says what it reads, sends and keeps

- Status: Accepted
- Date: 2026-12-08
- Decider: TJ, after a read of Hevy's API Developer Terms: "We should address this with a PR."
- Issues and PRs: #142
- Cited in code as: none
- Guide: [`CLAUDE.md`](../../CLAUDE.md), "The app presents itself as an unofficial companion for Hevy"; spec D-7a and D-7c in [`docs/SPEC.md`](../SPEC.md)

## Context

Hevy's developer site, where its docs moved after 2026-11-16, carries API Developer Terms. Two things they ask of an integration were missing here. Nothing a user reads first said the app is unofficial: the only such line was in `NOTICES.md`. And no page said what the app reads, where it sends it, what it keeps or how to disconnect it.

## Decision

The README's summary says Hevy Garmin Sync is an unofficial companion for Hevy, not affiliated with, sponsored by or endorsed by Hevy or Garmin. `docs/PRIVACY.md` says what the app reads, where it goes, what it keeps and for how long, how to disconnect it and remove what it made, and that a flaw exposing Hevy keys or data is reported to Hevy too. The README's Docs table links the page.

## Evidence

- 2026-12-08: Hevy's API Developer Terms, https://developers.hevy.com/terms, a page with no date or version. Its brand section lets an app use Hevy's name when the app presents itself as a companion or add-on, and bars a claim of sponsorship, endorsement or partnership. Its privacy section asks for a privacy policy that covers what is collected, how it is used and shared, how long it is kept and how to disconnect or have data deleted, and asks that Hevy be told of a security incident that touches Hevy data or credentials.
- 2026-12-08: the only statement that Hevy is not affiliated with this project was in `NOTICES.md`.
- 2026-12-08: `https://hevy.com/settings?developer` redirects to `https://developers.hevy.com/api-key`, and that page's script offers Revoke key (`docs/DATA.md`).

## Alternatives rejected

- A command that removes every Garmin workout the app made: spec S-3 keeps cleanup and uninstall commands out of scope. The app already takes its entries off the calendar and removes Hevy Trainer's workouts when their variables are turned off, so only the routines' workouts are deleted by hand.
- The same line on the status page: the page is seen only by someone who has already installed the app from the README.
- The line in `NOTICES.md` alone: a reader meets the README first.

## Consequences

Nothing checks the page against the code. A change that adds a call, a file in `DATA_DIR` or a place Hevy data goes updates `docs/PRIVACY.md` in the same PR, which is the `CLAUDE.md` rule. The README is one sentence longer.
