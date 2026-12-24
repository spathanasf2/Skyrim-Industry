# Skyrim Industry

What happens at the forge three days after the local bank is robbed?

Skyrim Industry is a planned PC Skyrim economy mod. A mine needs cash for payroll. If the bank cannot supply it, shifts stop, the smith draws down stored iron and a buyer may miss a sword delivery. A player can carry in cash, deliver iron, profit from the shortage or avert it entirely.

**Stage** · The isolated gem test passes and a 30-day economy model is ready to try. Skyrim integration is still ahead. The read-only census covers merchant inventories, loot paths, goods, recipes and selected economic settings. The [C2 playtest guide](docs/C2_PLAYTEST.md) covers the ongoing live merchant observations.

## Try the economy offline

Use Python 3.10 or later with the standard library. The trials use invented holdings and have no game dependency.

```powershell
python -B pilot.py
python -B pilot.py --html build/Payday.html
```

Open the generated `build/Payday.html` locally. Start on day three and try **Sell 20 iron on day 3**. Then delay it until day five. Inspect the buyer’s backlog and the price the smith offers. The [pilot guide](docs/PILOT.md) explains the assumptions and how to reproduce the counter experiment. The text report also supports `--json`.

Run `python -B trade.py` to follow one gem and 770 septims through a sale, wait, reload and resale. The [custody experiment](docs/STATUS.md#c3-and-the-custody-counter) tests deposits, withdrawals, bank purchases, carrying limits and freight.

## Map installed currency sources

Use Python 3.10 or later and the standard library. For a registered Skyrim Special Edition installation, run these commands from the project root in PowerShell.

```powershell
$game = (Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Bethesda Softworks\Skyrim Special Edition').'Installed Path'
python -B map_sources.py "$game\Data"
```

The report compares ten base merchant amounts, follows shared inventories, checks for possible gold in containers and NPC templates, and summarizes item and recipe coverage. It separates ordinary ruin urns from broader jar and urn name or model matches. See [the findings](docs/CURRENCY_AUDIT.md#ruin-urns-and-loose-change) and [the proposed stash experiment](docs/DESIGN.md#loose-change-and-hidden-stashes).

The default analysis order uses the five core masters followed by the entries in `Skyrim.ccc`. To choose another profile, pass `--order` with a UTF-8 file listing all selected plugin filenames in load order, one per line starting with `Skyrim.esm`. Put the file in the ignored `.local/` directory. Add `--json` for detailed local evidence. Keep that output private. The scanner reads the directory you specify and cannot verify a running game's active order.

## Run the synthetic census

The example and tests run without Skyrim.

```sh
python -B census.py tests/fixtures/census.json
python -B census.py tests/fixtures/census.json --json
python -B -m unittest discover -s tests -v
```

Five fictional merchants point to four holdings. Two share A. C uses the same template as A but has its own coins. A, B and C contribute **2,000 known coins**. D refers to a missing list, so the complete total is unknown.

The counter follows merchant references and counts each holding ID once. Each template supplies a nonnegative integer coin count or a reference to one fixed list. Missing references are reported per holding. Invalid amounts and duplicate IDs fail the run. The JSON report keeps live holdings and displayed buying power unknown.

## Reproduce the original two-record check

For an optional read-only check, pass the directory containing `Skyrim.esm` to the separate comparison tool. For a registered Skyrim Special Edition installation, use PowerShell from the project root.

```powershell
$game = (Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Bethesda Softworks\Skyrim Special Edition').'Installed Path'
python -B compare_merchants.py "$game\Data"
```

This earlier tool checks Arcadia’s vendor gold list and Caravan B’s direct coins across every plugin file in the directory. It stops if those paths disagree or have an unsupported structure. It leaves other inventory, conditional bonuses and in-game balances unmeasured. See [the evidence and limitations](docs/STATUS.md#installed-records).

## Project notes

- [Current task and evidence](docs/STATUS.md)
- [Design and open questions](docs/DESIGN.md)
- [Vanilla currency audit](docs/CURRENCY_AUDIT.md)
- [Roadmap and playtests](docs/ROADMAP.md)
- [Shared development instructions](AGENTS.md)

Local installation content and save files stay on the developer’s machine. An open-source license is pending selection.
