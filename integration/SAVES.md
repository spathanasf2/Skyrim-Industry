# M0 · Check three manual saves

[The counter trial](README.md#operator-trial) records the operator’s observations. This separate read-only check measures the **change in the player’s saved gold adjustment** across each interval. It cannot verify the cause, vault inventory, account claim, restart, retry or earlier reload. Keep the receipts and the independent purse readings for those checks.

## Run without a game

From the project root, run the following with Python 3.10 or later.

```powershell
python -B -m unittest tests.test_counter_saves -v
```

The tests create and remove a temporary `SI_M0` with invented saves. They run the CLI, compare repeated output, check that the files stay unchanged and exercise failure cases. The optional whole-save compression comparison runs when the [local LZ4 dependency](../docs/C2_PLAYTEST.md#verify-an-isolated-checkpoint) is available.

**Synthetic example.** Saved adjustments of +51, −49 and +51 yield the changes below. A negative adjustment is possible because this field records a difference from a base inventory. The absolute purse remains unknown.

| Interval | Checkpoints | Player gold change | Elapsed game hours |
| --- | --- | ---: | ---: |
| A to B | Opening to deposit | −100 | 6 |
| B to C | Deposit to withdrawal | +100 | 72 |
| A to C | Opening to withdrawal | 0 | 78 |

## Review a later isolated session

Use only a **dedicated disposable `SI_M0` directory** after the game has exited. Select three fresh manual slots by the operator’s notes. Replace the sample slot numbers with the actual A, B and C. The path below is an example for a profile using the standard game documents folder. The reader never creates a folder, installs a mod, launches Skyrim or changes a save.

```powershell
$testDir = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'My Games\Skyrim Special Edition\SI_M0'
python -B counter_saves.py $testDir Save7 Save9 Save10 --wait-hours 72
```

Omit `--wait-hours 72` for a trial without a scheduled wait. The flag checks the minimum elapsed game time between B and C before rounding the display. Elapsed hours include any gameplay between saves.

| Exit | Result | Interpretation |
| ---: | --- | --- |
| 0 | `match` | Both signed changes, the net and the available timing requirements agree. |
| 1 | `mismatch` | At least one measured change or requested wait disagrees. An unchanged net alone cannot pass. |
| 1 | `incomplete` | No measured disagreement, but a required adjustment or clock is unknown. Affected intervals are `null`. |
| 2 | Input rejected | Check the three manual slots, directory, file stability, character token, plugin groups, chronology and supported save format. |

The [reader](../counter_saves.py) requires distinct, increasing manual slots and header numbers, the same character token and increasing known game clocks. It checks that both ordered plugin groups match across all three saves, with Skyrim.esm first and SICounter.esp in the full group. This establishes neither the active profile nor plugin versions. The saved groups lose their relative interleaving.

Only a single explicit ordinary Gold001 adjustment in a fully decoded player inventory is comparable. Missing, duplicate, worn, leveled or unsupported entries leave evidence unknown. The [shared save decoder](../c2_save.py) supports small Skyrim SE version 12, form 78 saves with uncompressed or LZ4 bodies. It reads game time from two agreeing saved globals. The JSON omits filenames, paths, character details, plugin lists, coordinates and other inventory entries. Keep local observations private.
