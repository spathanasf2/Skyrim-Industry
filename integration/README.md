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
