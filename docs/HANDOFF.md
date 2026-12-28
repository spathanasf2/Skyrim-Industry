# Handoff | 28 December 2026

For whoever goes on, Claude, Codex or a person. This page says where the work stopped, what to do first and what not to touch. [STATUS.md](STATUS.md) holds the evidence, [ROADMAP.md](ROADMAP.md) the order of the steps, [DESIGN.md](DESIGN.md) the decisions and their reasons, and [FABRIC.md](FABRIC.md) the rules of the land.

## What this is about

Gold has weight and has to be defended. From that alone follow deposits, strongrooms, guards, shipments, robbers, loans and speculation. A land of 240 homes in ten towns lives by such rules behind the game, and Skyrim shows what becomes of it. **Everything emerges, nothing is scripted.** No message ever names a cause. The player notices effects later and elsewhere, and chooses which kind of economy to feed.

Before building anything, ask whether it is a rule from which something follows, or one more staged scene. The owner wants the first.

## Three states of the mod

| Where | What it is | How far it is proven |
| --- | --- | --- |
| `main` | Step 2: paydays, purses, rooms with a price, gold on the ground, weight. **This is installed in the owner's game**, with the weight of coin on | Played by Skyrim session by session, also with a copy of the owner's save |
| Branch `step3`, ca94d52 | Main and the crowd: people run for gold that lies in a street | Skyrim has played it as it was before the last repairs (98732c4). Of 54 claims of `crowd` one failed, and three of a trial with a copy of the owner's save. No coin was lost. The repairs after two reviews are **simulated only** |
| Branch `step3b` | All of `step3` and the rest of the gold rush: news, strangers, camps, carts, a second inn, words, prices of a house | **Simulated only** |

`main` stays where Skyrim has seen it. Neither branch may go to `main` or into the owner's game before its sessions have been played.

## What to do first

1. **Play the repaired crowd**, from `step3`: `heap`, `crowd`, `renew`, `weeks`, and then a copy of a real save. The section "People run for gold" of STATUS.md on that branch says what each has to show.
2. If it holds, it becomes the release `town-6`: whole suite, `integration.releases`, package into `.local/releases/town-6`, merge into `main`, ask the owner, back up the saves, install.
3. **Play the gold rush**, from `step3b`, in the order of the table in "The gold rush" of STATUS.md on that branch. It begins with `renew`, `eve2` and `renew2`, because those protect saves. `land` comes next and proves that Skyrim reckons with the shortened rules as the model does.
4. **A fault that `main` still has**, and both branches no longer: if an evening begins while the news of the one before are still being worked off, a heap of gold can vanish from the street while its coins are in the books. It goes with the next release.
5. Then the hand-over of bank, mine, smithy and hall to the land. It is the piece that lets a robbery of the bank reach the whole land, and it has no way back for a save. The roadmap says what comes after it.

The gold rush has had no review yet. Before it is released, somebody has to attack three things: coins and claims, saves in the middle of business, and what one sees in the street and in the halls.

## How to work here

- **One session at a time**, from a checkout that nobody edits: `python -B -m integration.live <name>`. Every session puts the player's setup back. If one ends in silence, run `python -B -m integration.session recover` before anybody plays.
- **Rehearse first:** `python -B -m integration.rehearse <name>` plays the same session without the game and finds most faults.
- **Never start the Papyrus compiler or assembler by hand.** They open windows that ask for old .NET versions. [compile.py](../integration/compile.py) knows how.
- **The whole suite takes 50 minutes with four processes**, and ten with thirteen. After a change run the tests of the module and its rehearsal, and the whole suite once before a release.
- **Every claim of a session needs a planted fault** that makes it fail. Several claims had passed for the wrong reason.
- Ask the owner before each installation, and once more for anything that changes how the game feels, such as weight.

## What Skyrim has taught

- A script lets one waiting caller through for each picture. Long work in the evening makes everybody else wait. That is why the scripts ask `SIBranch.Free()`.
- People lose their way in about one of four long walks before the player's eyes. Each needs somebody who notices and helps.
- The interrupt bit 0x4 of a package lets people stop to watch fights, and a fight outside the walls is enough.
- A quest that runs in an old save never gets a new alias. New people need a quest of their own.
- Two people who want the same bed have ended the game.
- The simulated game knows no elbows. Whether a hall can be walked through, only Skyrim tells.

## With a smaller model

Since 28 December 2026 helpers are to run on a smaller model, a few at a time. What has worked with every model:

- One helper, one set of files, one list of what "done" means, with the commands that prove it.
- Give the plan's section and the names of the functions. Do not let the helper look for them.
- Let one helper build and another attack. The attacker gets the code and no opinion.
- A helper never starts Skyrim, installs, commits or pushes.
- Keep the joining of parts, changes to saves and the rules of the land for a strong model or for small steps with the whole suite behind each.
