# Skyrim Industry

What happens at the forge three days after the local bank is robbed?

Skyrim Industry is a planned PC Skyrim economy mod. A mine needs cash for payroll. If the bank cannot supply it, shifts stop, the smith draws down stored iron and a buyer may miss a sword delivery. A player can carry in cash, deliver iron, profit from the shortage or avert it entirely.

**Stage** · Read-only merchant census. A playable build is still ahead.

## Run the synthetic census

Use Python 3.10 or later from the project root. The example and tests use only the standard library and run without Skyrim.

```sh
python -B census.py tests/fixtures/census.json
python -B census.py tests/fixtures/census.json --json
python -B -m unittest discover -s tests -v
```

Five fictional merchants point to four holdings. Two share A. C uses the same template as A but has its own coins. A, B and C contribute **2,000 known coins**. D refers to a missing list, so the complete total is unknown.

The counter follows merchant references and counts each holding ID once. Each template supplies a nonnegative integer coin count or a reference to one fixed list. Missing references are reported per holding. Invalid amounts and duplicate IDs fail the run. The JSON report keeps live holdings and displayed buying power unknown.

## Compare two installed records

For an optional read-only check, pass the directory containing `Skyrim.esm` to the separate comparison tool. For a registered Skyrim Special Edition installation, use PowerShell from the project root.

```powershell
$game = (Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Bethesda Softworks\Skyrim Special Edition').'Installed Path'
python -B compare_merchants.py "$game\Data"
```

This checks Arcadia’s vendor gold list and Caravan B’s direct coins across installed plugin versions. It stops if those paths disagree or have an unsupported structure. It leaves other inventory, conditional bonuses and in-game balances unmeasured. See [the evidence and limitations](docs/STATUS.md#installed-records).

## Project notes

- [Current task and evidence](docs/STATUS.md)
- [Design and open questions](docs/DESIGN.md)
- [Vanilla currency audit](docs/CURRENCY_AUDIT.md)
- [Roadmap and playtests](docs/ROADMAP.md)
- [Shared development instructions](AGENTS.md)

Local installation content and save files stay on the developer’s machine. An open-source license is pending selection.
