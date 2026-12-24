# Does the Riverwood chest keep sale proceeds?

In the [vanilla observation](../docs/CURRENCY_AUDIT.md#riverwood-trader--purchase-revisits), the player had spent 31 on a dagger. The merchant chest still had the extra 31 on entry two days later. After loading that entry and opening barter, the saved chest gold fell by 31 and most stock entries changed. We want the shop to keep its earnings until it pays someone.

**First live result** · Lucan kept the 31 septims with Respawns off. Other merchandise changed in both runs. These packages remain local and experimental. Keep them out of normal playthroughs.

Both runs loaded separate copies of the same 48-hour entry save and opened barter once. The player saw one plain Iron Dagger in each menu.

| Chest setting | Lucan's displayed gold | Saved chest gold before → after | Unchanged merchandise entries out of 42 |
| --- | ---: | ---: | ---: |
| Control, Respawns on | 790 | 781 → 750 | 6 |
| Hold, Respawns off | 821 | 781 → 781 | 7 |

The displayed budget includes gold outside the chest. Do not add these readings together. The [saved evidence](../docs/STATUS.md#live-riverwood-comparison) covers one visit per setting. Whether a shop that paid out coins also keeps its lower balance remains open.

## Reverse test after Lucan pays the player

The [original sale](../docs/STATUS.md#iron-dagger-sale) left Lucan with 786 displayed gold and 747 in the chest. The chest gained one Iron Dagger. The loose shop dagger was still present. This test asks whether the three coins Lucan paid stay gone when merchandise changes.

1. Use the [verified copy of Save 4](../docs/STATUS.md#reverse-riverwood-test) alone in `SI_RiverwoodSaleEntry` with both test ESPs off. Load it, step outside the shop, wait 24 hours twice and go straight back inside. Let the entry autosave finish. Quit to desktop without talking to Lucan or handling anything. If there is no autosave, make a new manual save inside before quitting.
2. Verify the actual shop entry against Save 4. Stop if the balances, inventory, loose dagger, plugin groups, location or elapsed time fail validation. Keep this visit separate from the old purchase profiles.
3. Start `SI_RiverwoodSaleControl` with the Control archive and a fresh copy of just the verified entry. Open barter once, read Lucan's gold and plain Iron Dagger count, close without trading, make a new manual save and quit. Repeat in `SI_RiverwoodSaleHold` with the Hold archive and its own identical copy. No further waits.

Use the paths in [the setup commands](../docs/STATUS.md#reverse-riverwood-test). Substitute the actual entry slot and two manual slots for these examples.

```powershell
$slot = 'Autosave2'
python -B riverwood_sale.py $c2dir $dataDir --visit $waitDir $slot
if ($LASTEXITCODE) { throw 'Review the sale visit before either replay' }
# After the two replays
python -B riverwood_results.py $dataDir $seedDir $slot $saleControl Save1 $saleHold Save1 --sale --since Save4
```

Only a Control increase of exactly three and a Hold change of zero yield `control_refilled_hold_stable`. A flat Control cannot establish that Hold prevented a refill. Check the displayed budgets independently. The report includes gold in the full chest comparison and tracks the sold dagger separately from the loose one.

## What changes

| Disposable profile | Enable exactly one archive | Chest setting |
| --- | --- | --- |
| SI_RiverwoodControl | `SIRiverwoodControl.zip` | Respawns on, as in the stock file |
| SI_RiverwoodHold | `SIRiverwoodHold.zip` | Respawns off |

Both archives are generated under `build/riverwood_test`. Each contains one ESP and no scripts or saves. The two ESP payloads differ at exactly one byte, the [container Respawns bit](https://github.com/TES5Edit/TES5Edit/blob/dev-4.1.5/Core/wbDefinitionsTES5.pas#L6342-L6369). They have distinct filenames so the save reader can detect the wrong branch.

Both override only `MerchantRiverwoodTraderChest` (00078C0C). They keep the winning Update.esm bounds, model references, record flags, weight and 26 starting inventory entries, including the corrected investor count of one. Both use the same plain label, “Riverwood Trader stock”, because the winning localized name is an index into a different plugin's string table. No faction links, placed references, cell settings or global vendor timers change. The chest has one placement (00078C0B) shared by two vendor factions. This test affects that shared shop, including anyone else using its stock.

Clearing the flag did not preserve the rest of the stock on this visit. We still need to trace how replacement goods enter the shop and who pays for them. Neither plugin adds coins back, grants stock or rewrites an existing save.

## Prepare privately

Run the [build and entry checks](../docs/STATUS.md#riverwood-respawn-test) from the checkout. The input is the local stock profile. The builder stops on mismatched vendor links, starting coin source, container layout, placement count or timer. It also checks each generated archive independently in the selected load order.

The entry helper reads **only Save 5 and Autosave 2** from the isolated C2 directory. It checks the recorded entry, matching character and plugin groups, 48 to 49 hours of elapsed time, stable decoded inventories and the deleted shop dagger. It stores verified copies under `.local/Riverwood/SI_C2`. It refuses to overwrite prior evidence. The source saves stay untouched. After autosave rotation, use the preserved copies for the trial. Never package or commit saves.

## Operator check

Use a separate disposable mod profile for each branch. Confirm that plugin activation, save paths and automatic saves are isolated before launch. Leave ordinary saves, vanilla C2 and the M0 counter profile outside both trials. The two test ESPs override the same record, so enabling both invalidates the comparison.

1. Start each branch from its own fresh copy of the preserved **Autosave 2**. Keep Save 5 in the private evidence folder as the purchase reference. Start a new game process for each branch.
2. Load the Riverwood Trader entry explicitly. Open Lucan's barter once. Record his displayed gold and plain Iron Dagger count. Close without buying, selling or moving anything.
3. Make one fresh manual save inside the shop within one game hour. Quit to desktop. Keep the manual slot and readings with that branch. Stop on a profile mismatch, missing content warning or unexpected character.

The two visits need no extra 48-hour wait. If both arms behave identically, a merchant timer or state already stored at initialization may dominate. A later test from before the first shop visit can distinguish existing-save behavior from a new setup.

## Read the outcome

Use the actual isolated endpoint directories, ending in `SI_RiverwoodControl` and `SI_RiverwoodHold`. The first trial used a separate Save 1 in each. The [reproduction commands](../docs/STATUS.md#live-riverwood-comparison) include the directory setup.

```powershell
$entryDir = Join-Path $PWD '.local/Riverwood/SI_C2'
python -B riverwood_results.py $dataDir $entryDir Autosave2 $controlDir Save1 $holdDir Save1 --since Save5
```

Read the chest's signed gold changes separately from the stock lists. A useful result would have all of the following.

- The control reproduces the 31 loss and stock change.
- The hold chest keeps all 31, with no unexplained gain. Its other entries remain stable.
- The player and Lucan's personal entries remain unchanged, the purchased dagger stays with the player and the loose reference remains deleted.
- The live menu shows whether the merchant can still spend the proceeds. An unchanged saved adjustment alone cannot establish purchasing power.

`gold_result` describes the direction of the gold changes. `result` compares all decoded chest rows. A stable hold is inconclusive if the control never loses gold. A difference in other stock can occur even when gold is stable. Exit 0 means both endpoints could be evaluated, 1 indicates incomplete or confounded evidence and 2 indicates invalid inputs. The reader checks saved plugin names and groups. It cannot verify the loaded files' bytes, the choices in barter or the character's history between saves.

If both lose the money, retire this flag as a sufficient fix for the existing-save case. Avoid automatic compensation. Restoring an amount without knowing its destination could create a second copy of real proceeds. The [funded shop trial](../merchant_trade.py) shows how a separate merchant ledger can keep receipts and pay for replacement stock.
