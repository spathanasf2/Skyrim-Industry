# Skyrim Industry | Shared development instructions

Build a persistent economy for Skyrim. A missed shipment can stop production, change prices and create work for the player. Preserve the causal chain in the simulation and make its effects visible in the world.

## Start a session

1. Read [the handoff](docs/HANDOFF.md) and [the current task and evidence](docs/STATUS.md). Inspect the working directory, Git root, pending changes and any more specific instructions. Preserve work already in progress.
2. If present, consult the private `Skyrim_Industry_HANDOFF.md` for local setup. Keep host details private. Read [the design](docs/DESIGN.md), [the census](docs/CURRENCY_AUDIT.md) or [the roadmap](docs/ROADMAP.md) as the task requires.
3. Keep work inside this dedicated checkout. Use local compute and project-local settings. Read an installed game profile only as needed for the task. Avoid changes to other repositories, global settings, original game files and ordinary player saves.
4. Keep this file authoritative for both coding tools. The root `CLAUDE.md` imports it. Maintain shared instructions here once.

## Work in order

- Begin with the vanilla census. Distinguish static configuration, actual holdings and displayed purchasing power. Record build, scope, coverage and uncertainty. Label synthetic examples clearly.
- Add one observable behavior and a failure test at a time. Use the simplest compatible local tools. Keep simulation rules independent of the game adapter.
- Use integers for coin and countable goods. Track physical inventory by distinct holding. Keep claims separate. Every completed transfer has two sides. Cancellation and replay must conserve holdings.
- Test a clean state, an earlier save and a repeated action where relevant. Show causes of shortages through the affected business. Never hard-code a production outcome to a robbery event.

## Finish a session

Run applicable tests and inspect the diff. Update [STATUS.md](docs/STATUS.md) with the exact reproducible commands, outcomes, remaining uncertainty and next action. Distinguish simulated, locally extracted and in-game evidence. Record accepted design changes in [DESIGN.md](docs/DESIGN.md).

Keep credentials, hostnames, saves, binaries, raw game data, extracted assets and local logs outside version control. Use synthetic fixtures for shared tests. Changing remotes and adopting a license are separate from local development.

## Commits and pushes

- Credit each assistant’s own commits to Codex or Claude. Set the identity per commit so the next contributor keeps their own attribution.
- Push routine progress to Gitea (`gitea`). Reserve GitHub (`origin`) for major checkpoints to conserve Actions minutes.
- Keep one shared history. At a checkpoint, push the same `main` commit to Gitea first and then GitHub. Verify both branch IDs. If histories diverge, reconcile them before pushing.
