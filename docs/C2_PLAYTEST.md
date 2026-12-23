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

## Keep the merchant experiment independent

Use the Riverwood Trader during normal business hours. Record any initial scripted conversation and keep quest progress, game time, Speech, perks, equipment and difficulty consistent across branches. Use Lucan for all three. Record the character's actual starting coins and inventory. The shortcut may supply gear that an ordinary start would lack.

Once the character has one ordinary gem to sell and enough money for one purchase, make a second manual save, `C2_Root`, before first entering the shop. Record the origin of the gem and funds. If supplies have to be staged, label that run separately and never include preparation in the trade deltas.

| Read together at each observation | Reference or action |
| --- | --- |
| Player coins | `player.GetItemCount 0000000F` |
| Lucan’s purse | `prid 00013487` then `GetItemCount 0000000F` |
| Linked inventory | `prid 00078C0B` then `GetItemCount 0000000F` |
| Same item in all three holdings | Repeat the counts with its base ID. An ordinary ruby is `00063B42`. |
| Displayed buying power | Read from barter only when the protocol calls for opening it. Leave blank otherwise. |

Confirm the selected reference after each `prid`. Leave unavailable readings blank. A failed selection is never a zero. The two vendor factions share the same chest. Count it once. Keep observation order consistent and record whether inspection appears to initialize inventory.

## Run the branches

- Reload `C2_Root` for each run. Record `before`, then leave Lucan untouched, sell exactly one gem or buy an item that raises his till. Record `after` and retain a separate post-action save for each run. In the untouched branch, close the equivalent observation interval without opening barter.
- For the 24, 48 and 72 game-hour revisits, reload the **same post-action save** independently each time. Wait away from the shop. Record elapsed time, then count the holdings before and after the first barter opening. Never use the previous revisit as the next starting save.
- Repeat one branch from the earlier root to check replay. Use a separate log for the repeat. For the 30-day baseline, branch an untouched control and a trading character from the same clean root. Record day zero and days 1–30 at consistent times. Log intervening transfers and visits.

## Record readings

Use one CSV per experiment. The following PowerShell commands create a blank schedule only when the target is absent.

```powershell
New-Item -ItemType Directory -Force -Path logs | Out-Null
if (!(Test-Path -LiteralPath logs/c2.csv)) {
    python -B c2_log.py template | Set-Content -Encoding utf8 -LiteralPath logs/c2.csv
}
python -B c2_log.py check logs/c2.csv
```

The 86 scheduled rows are placeholders. Use zero for a measured zero and leave unknowns blank. Record the build, profile, place, level, game time, Speech, perks and item. Use the same item within a run, and the same tracked item for the two daily series. Use the notes for conditions or extra transactions.

| Rows | `source_save` | `branch_id` |
| --- | --- | --- |
| Before and after one action | `C2_Root` | Post-action save label, for example `Sell0` |
| Before and after opening at one revisit | `Sell0` | Distinct visit label, for example `Sell24`, `Sell48` or `Sell72` |
| Daily series | `C2_Root` | One consistent label per series, distinct from the other runs |

The checker compares recorded pairs only. Net changes require readings from all three physical holdings. The displayed budget stays separate. An unexplained difference is a finding to investigate. It does not identify a payer, a mint or a sink.
