# Current work | C0 · Merchant census

**Initial handoff · December 23, 2026**

The design and a public-record sample are ready. Local extraction, game integration and the 30-day observation are pending. No runtime or toolchain has been selected.

## Next task

Create the first reproducible inventory count. Start with [the synthetic input](../tests/fixtures/census.json). Record build and tool availability separately. Then use the smallest available read-only path to compare a merchant with a gold list and a caravan with direct coins against the [currency audit](CURRENCY_AUDIT.md). If game data is unavailable, deliver and test the standalone counter first.

| Check | Passing behavior |
| --- | --- |
| Direct entry | Chest A contributes 750. |
| List entry | Chest B resolves to 500. |
| Shared inventory | Two merchants point to A. Count its contents once. |
| Reused template | C is a distinct holding of the same template as A. It contributes another 750. |
| Unresolved entry | D references a missing list. Report one unknown, a known subtotal of 2,000 and no complete total. |
| Repeatability | Two runs with the same input yield identical records in stable order. No input or game file changes. |

Use [the expected result](../tests/fixtures/census.expected.json) as a test oracle. Keep expected results out of the counter’s input. All fixture names and identifiers are invented. Define separate output fields for inventory identity, record source, resolved quantity, evidence type and unresolved reason. Keep installed paths and any raw extracts local.

## Session record

The initial checkpoint contains ten starter files on `main`. The private handoff and local settings are ignored.

| Evidence | Current result |
| --- | --- |
| Public record sample | 8,000 base coins across 10 selected merchant chest templates. This is a comparison point only. |
| Local build | Skyrim SE 1.7.104.0 matches the public sample’s build label. Creation Kit 1.7.99.0 and the Papyrus compiler are present. |
| Installed content | 80 plugin files. All 75 entries in `Skyrim.ccc` are present alongside Skyrim, Update, Dawnguard, HearthFires and Dragonborn. No default SE `plugins.txt` found. Effective load order is unverified. |
| Local tools | Git 2.49.0 and `python` 3.10.8 work. The `py -3.11` launcher failed here. No xEdit or SKSE loader found on PATH, and no SKSE loader in the game root. |
| Synthetic checks | Both JSON files parse. Test discovery found zero tests. The expected subtotal of 2,000 and one unresolved holding still need a counter and executable tests. |
| Local records and in-game evidence | No merchant records extracted. No game launch, save inspection or live balance measurements. |
| Next action | Build the standalone C0 counter and test it twice, then compare a shop and Caravan B against installed records. |

### Git connections

Local setup used `git init --initial-branch=main` and `git config --local remote.pushDefault gitea`. SSH URLs stay in local Git configuration. The [shared instructions](../AGENTS.md#commits-and-pushes) cover attribution and push frequency.

- Before the initial push, GitHub (`origin`) and Gitea (`gitea`) both accepted existing SSH authentication and returned zero refs with exit code 0. No project deploy keys were created.
- Gitea uses an existing local SSH host mapping. Bypassing SSH configuration caused timeouts. Normal Git commands worked on both remotes.
- All 12 sample paths below were ignored. The fixture checks still pass and test discovery still finds zero tests.

The initial push uses `git push --set-upstream gitea main` followed by `git push origin main`. Run these read-only checks in PowerShell. At a checkpoint both remote IDs should match local `main`. Between checkpoints GitHub can lag behind Gitea.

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

Continue with [C1](ROADMAP.md) after the synthetic counter is reproducible. Keep the census read-only. Bank gameplay comes after the census and the isolated gem test.
