# The Skyrim side

- [The Whiterun branch](#the-whiterun-branch) is the first playable part of the mod. [Its guide](../docs/BRANCH.md) explains what a player can do there.
- [Rehearse without Skyrim](#rehearse-without-skyrim) plays the compiled scripts in a simulated game.
- [Let Skyrim test itself](#let-skyrim-test-itself) replaces most manual trials with one command.
- [One account at the test counter](#m0--one-account-at-the-test-counter) is the older M0 prototype. The battery now covers its round trip.
- [The Riverwood chest](RIVERWOOD.md) compares merchant stock with and without the respawn flag.

## The Whiterun branch

| File | Purpose |
| --- | --- |
| [scripts/SIBranch.psc](scripts/SIBranch.psc) | The town's books and its daily schedule. Repeats [branch.py](../branch.py) with the same names in the same order. |
| [SITeller](scripts/SITeller.psc), [SIForgeBook](scripts/SIForgeBook.psc), [SINotice](scripts/SINotice.psc) | The account book, the smith's order book and the mine's notice |
| [SIShelf](scripts/SIShelf.psc), [SIGate](scripts/SIGate.psc), [SIPlayer](scripts/SIPlayer.psc) | The visible stock at the smithy, the strongroom that locks itself after a visit, and the signal that a save was loaded |
| [site.json](site.json) | Where everything stands: the pieces of the building by number, and each object of our own |
| [branch_plugin.py](branch_plugin.py) | Builds the plugin with every text and place. Refuses to build if a script property is missing or points at the wrong kind of record. |
| [esp.py](esp.py), [pex.py](pex.py), [compile.py](compile.py) | Write and check plugins, read compiled scripts, and compile without opening windows |

Build a zip for a mod manager. This installs nothing. It needs Skyrim Special Edition and its Creation Kit, with `Data\Scripts.zip` unpacked into the Data folder.

```powershell
python -B -m integration.branch_plugin
```

## Rehearse without Skyrim

```powershell
python -B -m integration.rehearse probe
python -B -m integration.rehearse battery
python -B -m integration.rehearse tour
```

The plugins and the compiled scripts run in a small simulated game, in seconds. [vm.py](vm.py) executes the compiled instructions and switches between scripts where Skyrim may do so. [fake_game.py](fake_game.py) supplies boxes, clocks, menus and saves. [rehearse.py](rehearse.py) reads the world back from the plugin itself, so a wrong link shows up too. [Its tests](../tests/test_integration_rehearse.py) let thieves, customers, saves and long waits interrupt every step of the branch. They need the Creation Kit's compiler and are skipped without it. In Skyrim most calls to the engine wait for the next frame. Add `--pace 1/60` to let time pass in every call here too.

The simulated game knows only what we have learned about the engine. It finds mistakes in the scripts. It cannot prove that Skyrim behaves as assumed.

## Let Skyrim test itself

```powershell
python -B -m integration.live probe
python -B -m integration.live battery
python -B -m integration.live tour
```

Each is one start of the game, and nobody has to touch the keyboard. Probe and battery save on the way and then let the player die. Skyrim loads the save it made last by itself, and the waiting script goes on in there. This shows whether everything survives a save without a second start. Add `--build` to compile and build without starting the game.

- **Probe** asks the engine what its files could not settle: whether boxes in unvisited rooms can be counted, whether they keep their coin for thirty-five days, whether a jump in time reaches the timers, and whether a waiting script survives a save.
- **Battery** plays eight branches side by side on one clock. They differ only in what happens to them. Each writes a journal, which [journal.py](journal.py) repeats in the reference. It also compares boxes, purse and books, sends four threads at one branch at once, and withdraws 100 coins after loading a save.
- **Tour** walks through both doors of the bank, checks that every object stands where the plan puts it, and takes a picture at each stop. [tour.py](tour.py) does the comparing. Somebody still has to look at the pictures. The last one shows the open account book. Add `--read OrderBook` or `--read MineNotice` for another page. The game shows only one page until somebody answers it. The tour also puts a townsman behind the counter and sends another from the smithy to the bank. This tells whether a later release can use a clerk and a courier. Neither belongs to the mod.

[session.py](session.py) keeps the player's setup safe. Before its first change it writes the original bytes of every file to `.local/sessions`. It refuses to start while Skyrim or another Steam game is running. Saves go to a new folder, so ordinary saves are never opened. The [installed mod](#install-the-mod-without-a-mod-manager) is out of the game during a test and comes back afterwards, byte for byte. No test starts if one of its files is missing or changed, or while it is being installed or removed. A worktree shares the `.local` folder of its main checkout, so its tests find the installed mod as well. If the PC loses power, this command puts everything back:

```powershell
python -B -m integration.session recover
```

**Run it before anybody plays.** Until the mod is back, a temporary `SkyrimCustom.ini` lets every game begin in the test's room and keeps ordinary saves out of reach. A save that is opened and written without the mod loses all it holds of it. Leave that file alone. The command removes it once everything is back. If it cannot, because `.local/sessions` has been cleaned, it says what to put right by hand.

A session takes two to five minutes. Start it where nothing cuts long commands short. `python -B -m integration.session status` tells whether one may start now. `recover --stop` first closes a game that a session left open. If something else changed a file in the meantime, `recover --keep` accepts that and keeps the original in the session's folder. In the plugin list it keeps the changes of others, takes the test out and puts the mod back.

# Install the mod without a mod manager

```powershell
python -B -m integration.install
python -B -m integration.install --status
python -B -m integration.install --remove
```

[install.py](install.py) adds the plugin, its start list and the compiled scripts to Skyrim's Data folder and switches the plugin on. A plugin that is on already keeps its place in the load order. The optional weight of coin stays out. It keeps a checksum of each file in `.local/installed.json`, so an update replaces only its own files and `--remove` deletes only those. If a file of the same name came from somewhere else, it stops before it changes anything. After an interruption, repeat the command or remove the mod before anybody plays. `--status` lists the files of an update that was cut short.

# M0 · One account at the test counter

This local prototype tests whether a single account and two real inventories follow the selected Skyrim SE save. The counter opens from the developer console. The [offline counter](../counter.py) remains the reference for the economic rules. **The game session and deployment still need verification.**

## Operator trial

Use only a prepared, disposable profile with the test package active and its own `SI_M0` save directory. Keep the vanilla census slots and ordinary saves untouched. The example below assumes a starting purse of 251. Any purse of at least 100 works. Record your own starting count.

1. Run `startquest SICounter` once. Close the console briefly to let the quest start. Run `cqf SICounter OpenCounter` and close the console to use the menu. Choose **Cancel** to check the opening values. Make a fresh manual save A.
2. Reopen with `cqf SICounter OpenCounter`. **Deposit 100** and record the receipt, including the last transfer day. After dismissing it, make a new manual save B. Quit to desktop.
3. Relaunch the same profile and load B. Reopen the counter without restarting the quest. Check the balance, then cancel. Wait in game, ideally three 24-hour waits where safe. Reopen and **Withdraw 100**. After dismissing the receipt, make a fresh manual save C and quit to desktop.
4. Relaunch and load C. Try **Withdraw 100** again. The second request must be refused. Load B again, then A. Open and cancel each time. Confirm each save's holdings and last transfer day. The current day can advance slightly while playing. For an independent purse check, use `player.getitemcount 0000000F`.

| Expected example | Purse | Vault | Claim | Last transfer |
| --- | ---: | ---: | ---: | --- |
| Cancel, save A | 251 | 0 | 0 | None |
| Deposit, save B, quit and reload | 151 | 100 | 100 | Deposit day |
| Withdraw, save C, quit, reload and retry | 251 | 0 | 0 | Withdrawal day |
| Reload B | 151 | 100 | 100 | Deposit day |
| Reload A | 251 | 0 | 0 | None |

Stop on a missing menu, unexpected change or halted counter. Record the last visible values and return to a known good disposable save. Avoid saving mid-transfer. Do not reset the quest, use console gold adjustments or remove the plugin from a save to recover the account.

**Minimal report.** Keep the three manual slot numbers, say whether the visible vault and claim matched each row, and note any discrepancy or unexpected retry. After closing Skyrim, the [read-only comparison](SAVES.md) can check supported player gold adjustments and game times. It cannot observe the menu, the vault, or the reload itself.

## Local preparation

From the repository root, use Python 3.10+ on Windows with the Skyrim SE Creation Kit compiler, assembler, flags and vanilla Papyrus sources already available.

```powershell
python -B counter_plugin.py --package
if ($LASTEXITCODE) { throw 'Counter build failed' }
python -B counter_plugin.py --check-stock
if ($LASTEXITCODE) { throw 'Stock check failed' }
python -B -m unittest tests.test_counter_plugin tests.test_integration_build tests.test_integration_counter -v
```

The [package builder](../counter_plugin.py) writes `build/counter_game/SICounter-test.zip` containing only `SICounter.esp` and `Scripts/SICounterScript.pex`. It performs no installation, activation or launch. A separate isolated deployment is necessary for the operator trial. Keep the plugin name unchanged. Confirm the active test profile isolates plugin changes, loose scripts, manual saves and autosaves before loading a disposable character. A different save directory alone does not isolate the plugin.

The optional stock check uses the five core masters and the census manifest. It resolves the currency record, checks for editor ID collisions within the selected record types, checks for existing loose counter files and reads the staged ESP last. It does not inspect other profiles or confirm a live load order.

To build just the script, run `python -B integration/build_counter.py` or pass `--game <Skyrim-SE-directory>`. The builder reads the installed path by default. It uses the installed .NET 4 runtime for the compiler subprocess and replaces private compiler metadata in temporary assembly before running the stock assembler. The assembler can order symbols differently across builds. Verify the structure and contents of each build.

## What the checks cover

- The plugin adds a manually started quest, an empty non-respawning container and a three-button message. It has no cell edits, scheduled polling, SKSE dependency or commercial loans.
- [OpenCounter](SICounterScript.psc) creates one persistent, disabled vault at first use. Cancel can initialize this empty reference. It moves no coin. The quest stores the reference, independent claim and last transfer day in its own fields. Each valid choice calls `RemoveItem` once with an explicit destination. Both inventory changes must match before the claim changes. An unexplained mismatch halts the trial without minting a replacement.
- When the menu closes, the script checks that the quest is still running and the same disabled vault still has the expected base. A failed check halts the counter before any transfer. A change in either coin count while choosing cancels the transfer. A nested request sees a busy counter.
- The [xEdit TES5 field definitions](https://github.com/TES5Edit/TES5Edit/blob/dev-4.1.5/Core/wbDefinitionsTES5.pas) and local record layouts informed the plugin writer. The game supplies the stock strongbox model. No game asset is packaged.
- Shared tests exercise the plugin and build failures with synthetic inputs. Local build checks include the ZIP, damaged bytecode and compiled branches against simulated inventory and clock calls. Without the local outputs these checks skip. Rebuild after editing the script.
- Only an isolated live trial can establish that Skyrim loads these records, opens the menu, transfers actual septims, preserves the disabled vault and restores the correct quest fields after a full restart. The post-transfer checks can detect discrepancies. They cannot guarantee atomic recovery from a crash or a save taken during a transfer.
