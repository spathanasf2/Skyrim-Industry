# C2 | The first outdoor save

Use a dedicated test character and an isolated save directory. Leave existing characters and their autosaves alone. Keep saves, screenshots, plugin lists and observation logs private.

## Get past Helgen once

1. Start Skyrim SE with the test save directory active. Before starting a new game, verify that the regular character saves are absent. On a fresh empty profile, Load and Continue should be unavailable. Stop if ordinary saves are visible.
2. At the **main menu**, before selecting New, open the console with the key below Esc on a US keyboard. Enter `set MQQuickStart to 3`, press Enter, close the console and choose **New**. See the [main-menu command](https://steamcommunity.com/sharedfiles/filedetails/comments/602186687) and [quick-start modes](https://steamcommunity.com/sharedfiles/filedetails/?id=136149109).
3. Create a distinct character. Choose Hadvar or Ralof and record the choice. If the cart starts, quit the test run and report it. The built-in shortcut targets the end of the escape. If still inside, use the nearby exit.
4. Once outdoors, let the companion finish talking. Check for **Before the Storm** and record whether **Unbound** is complete. Make a **new manual save** here, before heading down the path, choosing a stone, looting or trading. Call this checkpoint `C2_Exit` in notes. Keep it for restarts.

This is a quick-start test run. The shortcut can leave quest state different from a full escape. Use [the checkpoint reader](#verify-an-isolated-checkpoint) to check saved flags without further game input. To compare the live journal with those flags, record the journal and these console readings separately. The cleanup stage 1000 alone cannot establish stage 900 completion.

```text
GetStageDone MQ101 900
GetStageDone MQ101 1000
GetStage MQ102
GetStage MQ102A
GetStage MQ102B
```

If the follow-up quest is missing, preserve the readings and pause. Do not force quest stages. Verify the loaded content and keep quick-start and ordinary starts in separate logs.

## Verify an isolated checkpoint

Run [c2_save.py](../c2_save.py) from the project root. The first command installs the optional LZ4 reader inside the ignored project directory. Run it once if needed. The regular census and synthetic tests use the standard library.

```powershell
python -B -m pip install --disable-pip-version-check --no-input --only-binary=:all: --no-deps --no-cache-dir --target .local/C2/deps lz4==4.4.5
$game = (Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Bethesda Softworks\Skyrim Special Edition').'Installed Path'
$dataDir = Join-Path $game 'Data'
$testDir = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'My Games\Skyrim Special Edition\SI_C2'
python -B c2_save.py $testDir Save1 $dataDir
```

Specify the slot explicitly. The reader requires exactly one matching file under `SI_C2`. It skips the character name and thumbnail. Keep JSON output private. It supports small Skyrim SE version 12, form 78 saves with LZ4 or no whole-file compression. It never writes a save.

- `same_plugins` compares membership with the C1 profile. `same_order` checks relative order **within** each of the full and light lists. The two lists cannot establish the order between groups.
- `helgen_exit_distance` measures game units from the saved player position in Tamriel to the installed teleport destination of the Helgen Keep exit. It stays unknown if the profile comparison fails or the player is outside the Tamriel worldspace.
- `quests` records the saved flags and the status byte of each listed stage. Missing records remain unknown. A missing record, a zero byte and an absent stage are different observations. These values do not show the journal text or guarantee an ordinary playthrough.

For format details see FallrimTools' [save reader](https://github.com/mdfairch/FallrimTools/blob/main/src/main/java/resaver/ess/ESS.java), [actor position](https://github.com/mdfairch/FallrimTools/blob/main/src/main/java/resaver/ess/ChangeFormInitialData.java#L52-L70) and [quest fields](https://github.com/mdfairch/FallrimTools/blob/main/src/main/java/resaver/ess/ChangeFormQust.java#L58-L79), plus the [CommonLibSSE quest flags](https://github.com/CharmedBaryon/CommonLibSSE-NG/blob/main/include/RE/T/TESQuest.h#L19-L39).

## Prepare the Riverwood save

1. Preserve **manual Save 1**. If already on the road, continue to Riverwood. If resuming after closing the game, reactivate the isolated profile first.
2. Use a plain, legally owned item already in the inventory. For this run choose the **Iron Dagger** and keep the improved war axe. Unequip the dagger before selling. Avoid upgraded or enchanted variants. Skip the ruby hunt.
3. During shop hours, stand **outside Riverwood Trader**, before the first visit. Record the time, Speech, gold, chosen item and its starting count. Make a **new manual save** here. This is `C2_Root`. Stop before entering so all three trials start with the same shop state.

| Item | Base ID | Count before the sale |
| --- | --- | --- |
| Iron Dagger | `0001397E` | `player.GetItemCount 0001397E` |
| Iron War Axe | `00013790` | `player.GetItemCount 00013790` |
| Iron Sword | `00012EB7` | `player.GetItemCount 00012EB7` |
| Iron Ore | `00071CF3` | `player.GetItemCount 00071CF3` |

Check gold with `player.GetItemCount 0000000F`. Keep the same item ID for the sale and every revisit. If Lucan does not offer a positive price for the item, record that and reload the root for a different item. Keep the attempts separate.

### Compare saved inventory adjustments

With the [same paths](#verify-an-isolated-checkpoint), inspect one slot or compare two. Replace `Save2` with the actual new slot once it exists.

```powershell
$item = '0001397E'  # Substitute the chosen base ID above.
python -B c2_save.py $testDir Save1 $dataDir --item $item
python -B c2_save.py $testDir Save2 $dataDir --since Save1 --item $item
```

The second command compares saved adjustments for coins and the selected item across the player, Lucan and the linked chest. Omitting `--item` retains the original ruby comparison. Both files must carry the same character token and match the stock profile groups. The operator must establish the correct order and branch. `trader_door_distance` measures distance to the exterior door in Tamriel. It cannot establish first entry.

- `inventory_changes` distinguishes a missing record (`null`), a record without an inventory field (`no_inventory`), an unsupported layout and a decoded list. An equipped item may have a signed adjustment of zero.
- With `--since`, `entry_comparison` counts decoded IDs present on just one side, changed on both or identical. It compares the saved adjustment and decoded flags regardless of list order. Each ID counts once regardless of quantity. Missing, unsupported or duplicate-ID lists yield `null` for that holding. An ID absent from the saved adjustments may still appear in base stock.
- `adjustment_differences` compares only two decoded lists. A missing entry in a decoded list contributes zero adjustment. A missing or undecodable list leaves that comparison unknown. An entry marked `leveled` replaces the direct count in the player estimate. If that marker changes, the comparison for that item remains unknown. A restock can replace the underlying stock, so the differences alone cannot prove where a payment went.
- `adjustment_net` sums those differences across player, purse and chest separately for gold and the chosen item. An unknown difference leaves that sum unknown. Zero means the three saved changes balance for that ID over this interval.
- `player_estimate` combines direct base items with supported saved adjustments. It resolves items in the five core masters only when their saved full-plugin slots match. The tracked sale item must come from Skyrim.esm. Conditional base lists, duplicate adjustments, negative estimates and unsupported input suppress the projection. Neither the purse nor chest receives a projected balance. Keep these estimates out of the live CSV.

See the [actor layout](https://github.com/mdfairch/FallrimTools/blob/main/src/main/java/resaver/ess/ChangeFormACHR.java#L63-L101), [reference layout](https://github.com/mdfairch/FallrimTools/blob/main/src/main/java/resaver/ess/ChangeFormRefr.java#L66-L103), [inventory entry](https://github.com/mdfairch/FallrimTools/blob/main/src/main/java/resaver/ess/ChangeFormInventoryItem.java#L35-L42) and [base counts and adjustments](https://github.com/CharmedBaryon/CommonLibSSE-NG/blob/main/src/RE/T/TESObjectREFR.cpp#L308-L355).

### Check the loose shop dagger

For a pair of Riverwood Trader saves, add `--placed-ref 0005ABE7` to the comparison with `--item 0001397E`. Use the reference for the loose object and the base ID for inventory counts. Keep the three-inventory net visible. The separate `placed_item.nondeleted_change` counts the change in references without the deletion flag. The combined result is `placed_item.item_net_including_placement`.

The reader checks the winning base, ownership and simple single-item layout. Both saves must identify the shop and supply a supported reference record there. A missing record leaves the comparison unknown. A supported record with no flags override uses the verified static flags. The [reference layout](https://github.com/mdfairch/FallrimTools/blob/main/src/main/java/resaver/ess/ChangeFormRefr.java#L50-L74) places [form flags](https://github.com/mdfairch/FallrimTools/blob/main/src/main/java/resaver/ess/ChangeFormFlags.java#L32-L35) after movement data. The [deletion bit](https://github.com/CharmedBaryon/CommonLibSSE-NG/blob/main/include/RE/T/TESForm.h#L46-L70) is `0x20`. This check cannot by itself establish visibility, an engine event or a restock.

## Keep the merchant experiment independent

Use the Riverwood Trader during normal business hours. Record any initial scripted conversation and keep quest progress, game time, Speech, perks, equipment and difficulty consistent across branches. Use Lucan for all three. Record the character's actual starting coins and inventory. The shortcut may supply gear that an ordinary start would lack.

Use the [pre-shop save](#prepare-the-riverwood-save) for all three trials. If supplies have to be staged, label that run separately and never include preparation in the trade deltas.

| Read together at each observation | Reference or action |
| --- | --- |
| Player coins | `player.GetItemCount 0000000F` |
| Lucan’s purse | `prid 00013487` then `GetItemCount 0000000F` |
| Linked inventory | `prid 00078C0B` then `GetItemCount 0000000F` |
| Same item in all three holdings | Repeat the counts with the chosen base ID from the table above. |
| Displayed buying power | Read from barter only when the protocol calls for opening it. Leave blank otherwise. |

Confirm the selected reference after each `prid`. Leave unavailable readings blank. A failed selection is never a zero. The two vendor factions share the same chest. Count it once. Keep observation order consistent and record whether inspection appears to initialize inventory.

## Run the branches

- Reload `C2_Root` for each run. Record `before`, then leave Lucan untouched, sell exactly one unit of the chosen item or buy an item that raises his till. Record `after` and retain a separate post-action save for each run. In the untouched branch, close the equivalent observation interval without opening barter.
- Record the entry autosave slot for **each** branch before the next reload. Use it as a saved cross-check while it is still available. A separate visit can generate different inventory. Do not subtract the untouched control's balances from a sale and call that the trade price.
- For the 24, 48 and 72 game-hour revisits, reload the **same post-action save** independently each time. Wait away from the shop. Record elapsed time, then count the holdings before and after the first barter opening. Never use the previous revisit as the next starting save.
- To reduce manual work, use the shop entry autosave for the pre-barter comparison. Record Lucan's gold and the offered quantity of the tracked item, close without trading and make one new save. Check both slots before the next visit. If the entry autosave is missing, use a manual save before barter or leave that comparison unknown. A quicksave works if its slot is unambiguous and read before reuse.
- Repeat one branch from the earlier root to check replay. Use a separate log for the repeat. For the 30-day baseline, branch an untouched control and a trading character from the same clean root. Record day zero and days 1–30 at consistent times. Log intervening transfers and visits.

### Capture entry before the slot rotates

Use [c2_watch.py](../c2_watch.py) only for the isolated Riverwood test. Once the temporary profile is active and before the visit, start the observer with the [checkpoint paths](#verify-an-isolated-checkpoint). Save 5 is the purchase baseline. Use Save 3 for untouched or Save 4 for sale. Keep the output in ignored local logs.

```powershell
$log = Join-Path logs ("visit-" + [guid]::NewGuid() + ".jsonl")
python -B c2_watch.py $testDir Save5 $dataDir --watch | Tee-Object -FilePath $log
```

Check the baseline line before leaving the shop. The observer reads only new or updated isolated slots after two matching polls. It skips outdoor observations and stops when the session override disappears or changes. It sends no game input. Each shop observation is relative to the chosen baseline. Use the save order, elapsed time and player's report to identify the correct pair. A missing, ambiguous or unverified entry leaves the opening effect unknown. The observer cannot prove how the character reached the shop or read the barter menu.

To repeat a comparison without watching, replace `--watch` with `--review Save6 Save7` for the original 24-hour purchase revisit's two manual saves. Keep saved counts separate from the live CSV.

### Compare a single opening

Use [c2_pair.py](../c2_pair.py) to subtract the entry adjustments from the adjustments after barter. Supply exactly the two reviewed shop observations from one visit in chronological order. Confirm which slots those are from the playtest notes. A recorded slot can be reused. The [entry check](EARLIER.md#check-a-replay-before-repeating-the-wait) can flag a change in the observed data before a replay.

For the **48-hour purchase replay only**, use the [checkpoint paths](#verify-an-isolated-checkpoint) and set `$entry` to the original single-entry observer log. Set `$newSlot` to the actual fresh manual slot. Keep both files under the ignored logs directory.

```powershell
$pair = Join-Path logs ("replay-" + [guid]::NewGuid() + ".jsonl")
python -B c2_watch.py $testDir Save5 $dataDir --review Autosave2 $newSlot | Set-Content -LiteralPath $pair -Encoding UTF8
if ($LASTEXITCODE) { throw 'Review failed' }
python -B c2_pair.py $pair --branch Save5 --hours 48 --captured $entry
```

If the slot rotated or the observer cannot verify a checkpoint, leave the comparison unknown. For a different visit use its own branch, hours and slots. Omit `--captured` when there was no separate watch capture. The result reports signed changes for the selected pair only. A positive or negative net can have causes outside the tracked holdings. Keep the replay’s menu observations separate from the original incomplete trial.

### Look for a corresponding coin movement

After selecting two verified shop checkpoints, run `python -B c2_gold.py $testDir Save8 $dataDir --since Autosave2` with the actual slots. This optional report counts gold increases and decreases in decodable fixed holdings across the save. It keeps identities and plugin lists private. Inspect the exclusion counts and the selected chest change alongside the net. Even an exact positive match is only a possible counterpart.

The actor reader handles [extra-data tags 29, 45 and 91](https://github.com/mdfairch/FallrimTools/blob/main/src/main/java/resaver/ess/ChangeFormExtraDataData.java) in the actor prefix. It accepts [inline NPC changes](https://github.com/mdfairch/FallrimTools/blob/main/src/main/java/resaver/ess/ChangeFormNPC.java#L55-L114) only when their flags are zero. It leaves other layouts unknown. Two independently rounded times relative to a baseline can differ by 0.001 hours from the direct interval.

## Record readings

Keep the scheduled `hours` separate from the reader's `elapsed_game_hours`. The latter includes walking and dialogue. The reader checks the fractional part of `GameDaysPassed` (`00000039`) against `GameHour` (`00000038`) to within one game minute. It reads the [first data table](https://github.com/mdfairch/FallrimTools/blob/main/src/main/java/resaver/ess/FileLocationTable.java#L38-L48) and [global variables](https://github.com/mdfairch/FallrimTools/blob/main/src/main/java/resaver/ess/GlobalVariableTable.java#L33-L41). Missing or inconsistent clocks leave elapsed time unknown.

Use `displayed_items` for the quantity the merchant offers in barter. Keep that figure separate from the player, purse and chest counts. Older logs without this column remain readable. Neither menu value contributes to the physical net.

Use one CSV per experiment. The following PowerShell commands create a blank schedule only when the target is absent.

```powershell
New-Item -ItemType Directory -Force -Path logs | Out-Null
if (!(Test-Path -LiteralPath logs/c2.csv)) {
    python -B c2_log.py template | Set-Content -Encoding utf8 -LiteralPath logs/c2.csv
}
python -B c2_log.py check logs/c2.csv
```

The 86 scheduled rows are placeholders. New templates use `sale`. The checker accepts older `gem_sale` rows as the same trial. Record the actual base ID in `item`. Use zero for a measured zero and leave unknowns blank. Record the build, profile, place, level, game time, Speech and perks. Use the same item within a run, and the same tracked item for the two daily series. Use the notes for conditions or extra transactions.

| Rows | `source_save` | `branch_id` |
| --- | --- | --- |
| Before and after one action | `C2_Root` | Post-action save label, for example `Sell0` |
| Before and after opening at one revisit | `Sell0` | Distinct visit label, for example `Sell24`, `Sell48` or `Sell72` |
| Daily series | `C2_Root` | One consistent label per series, distinct from the other runs |

For each row with all three merchant readings, `display_checks` subtracts the purse and chest counts from the displayed budget. A nonzero difference is a finding to investigate. Leave a missing count blank, even if the other two numbers suggest its value.

The checker compares pairs with at least one shared reading. Net changes require readings from all three physical holdings. The displayed budget stays separate. For an immediate one-item trade, `player_coins_for_one_item` gives the magnitude of the player coin change when the measured action identifies both merchant and item and has both player counts before and after. A later visit cannot supply a missing identity. Record extra transactions separately. This value alone cannot establish a quoted price or the payer.
