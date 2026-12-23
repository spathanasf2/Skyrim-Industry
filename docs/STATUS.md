# Current work | C1 · Map vanilla sources

**C0 complete.** The read-only [counter](../census.py) reproduces the synthetic census. A separate [comparison tool](../compare_merchants.py) checked two base-gold paths in installed Skyrim Special Edition files. No game was launched or save inspected.

## Next action

Expand the installed comparison to the other eight [sample templates](CURRENCY_AUDIT.md#ten-merchant-chest-records). Record the selected profile and effective load order before choosing between conflicting versions. Keep conditional sources separate. Track placed inventory references before adding holdings across merchants. See [the roadmap](ROADMAP.md) for C1 coverage and the later in-game protocol.

## Reproduce C0

Run from the project root with Python 3.10 or later. These commands need only the standard library and synthetic data.

```powershell
python -B census.py tests/fixtures/census.json
python -B census.py tests/fixtures/census.json --json
1..2 | ForEach-Object {
    python -B -m unittest discover -s tests -v
    if ($LASTEXITCODE) { throw 'Census tests failed' }
}
```

All **17 tests passed twice** on Python 3.10.8. Both command formats produced byte-identical output on repeat. The JSON summary matched every field of the [expected result](../tests/fixtures/census.expected.json). Only the tests use that file. The suite includes synthetic plugin records with invented amounts, a nonzero master slot, stock changes, conflicting overrides, a conditional list, missing records and truncated input.

### Synthetic evidence

Five merchants reference four distinct holdings in the [input](../tests/fixtures/census.json).

| Holding | Source | Configured coins | Result |
| --- | --- | ---: | --- |
| A | Direct | 750 | Two merchants share one holding. |
| B | Fixed list | 500 | One list reference resolves. |
| C | Direct | 750 | Same template as A, separate inventory. |
| D | Missing list | Unknown | `missing_list` keeps the complete total unknown. |

The known subtotal is **2,000**. The JSON report preserves a null complete total, null live coins and null displayed buying power. Once every reference resolves, a zero balance counts as known.

## Installed records

Skyrim SE **1.7.104.0** matches the [public sample](CURRENCY_AUDIT.md#ten-merchant-chest-records) build label. Of the ten sampled templates worth 8,000 base coins in the public index, two base entries were checked locally. Each matched its public amount.

| Template in Skyrim.esm | Selected path | Installed versions of the container | Base coins |
| --- | --- | --- | ---: |
| Arcadia’s Cauldron `0009CD45` | One `VendorGoldApothecary` (`00072AE8`) with one level-one `Gold001` entry and zero chance of no item | Skyrim.esm | 500 |
| Caravan B `0007434D` | Direct `Gold001` (`0000000F`) | Skyrim.esm, Dawnguard.esm, HearthFires.esm | 750 |

All three Caravan B versions agree on the selected cash entry. They are versions of one template. The reader checks editor IDs and follows the Skyrim.esm master index in each file. It stops on disagreement, missing targets or unsupported target layouts, including deleted or compressed records. See the [plugin format reference](https://github.com/BadDogSkyrim/BethesdaLibrary/blob/main/docs/file-formats/plugins.md) for record and group headers.

An independent local inspection also found Investor and Master Trader list references in both chests. The comparison command follows only the two base paths above. It does not evaluate perk conditions, other inventory entries, placed holdings, merchant purses or the barter display.

The Data directory contained 80 plugin files. All 75 entries in `Skyrim.ccc` were present alongside Skyrim, Update, Dawnguard, HearthFires and Dragonborn. No default SE `plugins.txt` was found. The scan covers the installed directory, and the active profile and winning load order remain unverified.

```powershell
$game = (Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Bethesda Softworks\Skyrim Special Edition').'Installed Path'
$dataDir = Join-Path $game 'Data'
python -B compare_merchants.py $dataDir
python -B compare_merchants.py $dataDir
```

The comparison produced byte-identical output twice. The two fixture hashes were unchanged. Sizes and last-write times for the fixtures and 80 plugin files were unchanged. No raw records or local paths were exported.

## Setup notes

Creation Kit 1.7.99.0 and the Papyrus compiler are present. Git 2.49.0 and `python` 3.10.8 work. The `py -3.11` launcher failed here. No xEdit or SKSE loader was found on PATH, and no SKSE loader was found in the game root. No game runtime integration has been selected.

### Git connections

Local setup used `git init --initial-branch=main` and `git config --local remote.pushDefault gitea`. SSH URLs stay in local Git configuration. The [shared instructions](../AGENTS.md#commits-and-pushes) cover attribution and push frequency.

- Initial checkpoint `032142e` was verified on GitHub (`origin`) and Gitea (`gitea`) via existing SSH authentication. No project deploy keys were created.
- Gitea uses an existing local SSH host mapping. Bypassing SSH configuration caused timeouts. Normal Git commands worked on both remotes.
- All 12 sample paths below were ignored.

The initial push used `git push --set-upstream gitea main` followed by `git push origin main`. At a checkpoint both remote IDs should match local `main`. Between checkpoints GitHub can lag behind Gitea.

```powershell
git status --short --branch
git config --local --get remote.pushDefault
git rev-parse --abbrev-ref 'main@{upstream}'
git check-ignore -- Skyrim_Industry_HANDOFF.md .local/ssh/project local/settings.json .env .env.local exports/records.json saves/test.ess logs/example.log Data/Skyrim.esm build/test.dll project.key project.pem
git rev-parse main
git ls-remote --exit-code gitea refs/heads/main
git ls-remote --exit-code origin refs/heads/main
```

### Repeat the readiness checks

Run in PowerShell from the project root.

```powershell
git rev-parse --show-toplevel
git --version
python --version
python -B -m json.tool tests/fixtures/census.json > $null
python -B -m json.tool tests/fixtures/census.expected.json > $null
python -B -m unittest discover -s tests -v

$game = (Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Bethesda Softworks\Skyrim Special Edition').'Installed Path'
(Get-Item "$game\SkyrimSE.exe","$game\CreationKit.exe").VersionInfo.FileVersion
Test-Path "$game\Papyrus Compiler\PapyrusCompiler.exe"
$plugins = (Get-ChildItem "$game\Data\*" -File -Include *.esm,*.esl,*.esp).Name
$ccc = Get-Content "$game\Skyrim.ccc" | Where-Object { $_ -match '\.(esm|esp|esl)$' }
$plugins.Count
$ccc.Count
$ccc | Where-Object { $_ -notin $plugins }
$plugins | Where-Object { $_ -notin $ccc }
Test-Path "$env:LOCALAPPDATA\Skyrim Special Edition\plugins.txt"
Get-Command SSEEdit,TES5Edit,xEdit,skse64_loader -ErrorAction SilentlyContinue | Select-Object Name
Test-Path "$game\skse64_loader.exe"
```

Keep the census read-only. Bank gameplay comes after the census and the isolated gem test.
