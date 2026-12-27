# Skyrim Industry

What happens at the forge a week after the local bank is robbed?

Skyrim Industry is an economy mod for Skyrim Special Edition on the PC. A mine needs cash for payroll. If the bank cannot supply it, shifts stop, the smith draws down stored iron and a buyer may miss a sword delivery. A player can carry in cash, deliver iron, profit from the shortage or avert it entirely.

**What there is to see** · A bank, a mine and a smithy in Whiterun share one supply of coin and iron. Eight people live from it, and the ordinary shops of the city feel what happens to it. Behind them live 240 households in ten towns, each with a purse, a trade and choices of its own. In Whiterun and Riften that shows:

- **Prices.** Bread, ale, mead and iron ingots cost what the land asks for them today. Somebody earns what you pay, and what you sell is paid for out of somebody's till.
- **Paydays in person.** At two farms before Whiterun the master fetches a bag of coin from the bank. At six the hands stand in line, and each gets real septims. The bag can be robbed, and then they stand there with nothing.
- **Inns that fill by themselves.** People go to the Bannered Mare because there is coin for a mug in their pocket.
- **Rooms with a price.** Beds are few. They cost more the fewer are left, and in a full house a stranger lies in the bed that you know and sells it.
- **Gold on the ground.** What you drop lies there in purses, sacks or a heap. On a market or by a road people find it and carry it home.
- **Coin that weighs, if you want it.** A switch of the installer lets a hundred septims weigh one. It is off unless you ask for it.
- **Strongrooms that lend.** The keepers of the land look at the pledge before they lend, and pay themselves less when they own less. Whoever got no pay asks for a loan before begging. So far that happens only in the books.

[The guide](docs/BRANCH.md) says what you can do there. Its first part gives nothing away.

**Stage** · The second release, with the bank in its house, is installed and has been played by Skyrim [by itself](integration/README.md#let-skyrim-test-itself). Prices, guests and lived-in rooms are the release after it, and Skyrim has played them for two weeks of game time. Paydays, rooms for rent, gold on the ground and weight are built and joined to it. In the simulated game all of their sessions hold. In Skyrim they ran twice on 27 December 2026. In the second round five of the first eight sessions held completely. The causes of the rest are being repaired, and the next round is open. [STATUS.md](docs/STATUS.md#seen-in-skyrim-all-parts-together) lists every session and keeps apart what was simulated, read in files and seen in the game. What a player does in the bank and at the mine does not reach the land behind it yet. [That comes next](docs/ROADMAP.md#the-fabric-enters-the-game-in-seven-steps).

**Earlier trials** · The economy also runs offline in several experiments, listed below. The [C2 playtest guide](docs/C2_PLAYTEST.md) covers observations of unmodified merchants. Keep them separate from tests of the mod.

**Riverwood experiment** · In a [paired 48-hour replay](integration/RIVERWOOD.md), Lucan kept the 31 septims from a dagger purchase when his shop chest's Respawns flag was off. His budget showed 821 with the flag off and 790 with it on. Merchandise changed in both runs. These plugins are for disposable profiles only.

## Try the economy offline

Use Python 3.10 or later with the standard library. The trials use invented holdings and have no game dependency.

```powershell
python -B branch.py --days 20
python -B town_trial.py
python -B workshop.py
python -B pilot.py
python -B pilot.py --html build/Payday.html
```

`branch.py` shows the playable town in a quiet week and after three robberies of different size. The Skyrim scripts follow the same rules.

Open `build/Town.html` for a [side-by-side month](docs/TOWN.md). Start with **The second payday** on day five. Compare the mine's wages, receipts and overdue orders. Try **Cheap iron** and switch between a hired wagon and the local forge. Each report works offline.

Open `build/Industry.html` to try five decisions. As the bank owner, start with the 300-coin loan and choose **Recall the loan**. Try lending 110 and then 111. The other tabs explore transfers, rival suppliers, insurance and timber.

Open the generated `build/Payday.html` locally. Start on day three and try **Sell 20 iron on day 3**. Then delay it until day five. Inspect the buyer’s backlog and the price the smith offers. The [pilot guide](docs/PILOT.md) explains the assumptions and how to reproduce the counter experiment. The text report also supports `--json`.

Run `python -B trade.py` to follow one gem and 770 septims through a sale, wait, reload and resale. The [custody experiment](docs/EARLIER.md#c3-and-the-custody-counter) tests deposits, withdrawals, bank purchases, carrying limits and freight.

| Experiment | Text command | Notes |
| --- | --- | --- |
| A shop keeps its receipts and pays for replacements | `python -B merchant_trade.py` | [Riverwood comparison](docs/CURRENCY_AUDIT.md#looking-for-the-other-side-of-the-31) |
| The owner's bank funds the local mine | `python -B town.py` | [A missed shift and a wage advance](docs/TOWN.md) |
| Imports and uncontracted cargo | `python -B markets.py` and `python -B speculation.py` | [Orders and prices](docs/MARKETS.md) |
| Rival banks and a player-owned branch | `python -B banking.py` | [Accounts and lending](docs/BANKING.md) |
| Wagons, underwriting, timber and military demand | `python -B corridor.py` | [Funding and supplies](docs/CORRIDOR.md) |
| Reproducible scenario sweep | `python -B stress.py` | [Coverage](docs/CORRIDOR.md#reproducible-stress-checks) |

## Map installed currency sources

Use Python 3.10 or later and the standard library. For a registered Skyrim Special Edition installation, run these commands from the project root in PowerShell.

```powershell
$game = (Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Bethesda Softworks\Skyrim Special Edition').'Installed Path'
python -B map_sources.py "$game\Data"
python -B roadside.py "$game\Data"
```

The report compares ten base merchant amounts, follows shared inventories, checks for possible gold in containers and NPC templates, and summarizes item and recipe coverage. It separates ordinary ruin urns from broader jar and urn name or model matches. See [the findings](docs/CURRENCY_AUDIT.md#ruin-urns-and-loose-change) and [the proposed stash experiment](docs/DESIGN.md#loose-change-and-hidden-stashes).

The second command [screens possible roadside placements](docs/CURRENCY_AUDIT.md#proximity-to-roads-in-tamriel). It checks distances between placed objects. It cannot determine what the player can reach, what a container holds in a save or whether it belongs to a grave.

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

This earlier tool checks Arcadia’s vendor gold list and Caravan B’s direct coins across every plugin file in the directory. It stops if those paths disagree or have an unsupported structure. It leaves other inventory, conditional bonuses and in-game balances unmeasured. See [the evidence and limitations](docs/EARLIER.md#installed-records).

## Project notes

- [Current task and evidence](docs/STATUS.md)
- [The Gildergate Bank: what a player can do, and how the town works](docs/BRANCH.md)
- [The fabric: 240 households in ten towns, the rules of the next steps](docs/FABRIC.md)
- [The Skyrim side: plugin, rehearsal, live tests and installation](integration/README.md)
- [Design and open questions](docs/DESIGN.md)
- [Vanilla currency audit](docs/CURRENCY_AUDIT.md)
- [Roadmap and playtests](docs/ROADMAP.md)
- [Shared development instructions](AGENTS.md)

Local installation content and save files stay on the developer’s machine. An open-source license is pending selection.
