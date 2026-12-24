# ChEMBL Molecules Scraper: Agent Skill (SKILL.md) for coding agents

ChEMBL Molecules Scraper is an Apify Actor that searches ChEMBL compounds by preferred name or ChEMBL ID through the EMBL-EBI ChEMBL Data Web Service and returns one structured row per compound with ChEMBL ID, preferred name, molecule type, development phase, first approval year, molecular formula, molecular weight, ALogP, canonical SMILES, InChI key and source URL. This repository packages the Actor as a portable agent skill (`skills/chembl-molecules-scraper/SKILL.md`) so Claude Code, Cursor, Codex, Gemini CLI and other agents that load Agent Skills can pull compound rows for drug-discovery research, cheminformatics catalogues, property lookups, repurposing screens and medicinal chemistry datasets without writing ChEMBL API code.

The skill teaches an agent when to use the Actor, which two input keys it reads, what each live run costs today, what has been verified on the live build and ChEMBL API, how to handle null chemical fields and failed zero-match runs, and how to filter returned rows locally. The bundled Python script uses only the standard library, prints JSON rows, filters by molecule type, phase, approval year, weight, ALogP, SMILES presence and text, sorts the rows and can write them to a file.

## Install

```bash
npx skills add benthepythondev00/chembl-molecules-scraper-skill --skill chembl-molecules-scraper -y
```

Requires an Apify API token in `APIFY_TOKEN` (or the Apify CLI sign-in) for live runs. A dry run needs no token.

## Quick start

```bash
export APIFY_TOKEN=...
python3 skills/chembl-molecules-scraper/scripts/query_chembl_molecules.py \
  --query "aspirin" --max-results 3
```

Preview the exact request and charge cap without spending:

```bash
python3 skills/chembl-molecules-scraper/scripts/query_chembl_molecules.py \
  --query "aspirin" --max-results 3 --dry-run
```

Filter and sort returned rows locally without another Actor call:

```bash
python3 skills/chembl-molecules-scraper/scripts/query_chembl_molecules.py \
  --query "statin" --max-results 50 --approved --min-weight 300 --max-alogp 5 --has-smiles --sort approval
```

Pricing checked on the live Store record on 2026-12-24 is tiered pay per event since 2026-08-02T09:42:00Z: `$0.002` per returned compound on the Apify Free plan (`$2.00` per 1,000) plus `$0.00005` per Actor Start event at 512 MB. Higher plans pay less: Bronze `$0.0018` per compound, Silver `$0.0017`, Gold `$0.0016`, with start events from `$0.000045` down to `$0.00004`. The live page shows `from $1.60 / 1,000 results`. The bundled CLI caps `maxTotalChargeUsd` at `maxResults * $0.002 + $0.00005`, so 3 rows cap at `$0.00605` and 10 rows at `$0.02005`. State the estimated cost before the first run and keep the cap.

## What does a live run return?

A live run on 2026-12-22 on build 1.0.3 (run `En7eeoet6QggEeh1U`) with `{"query":"aspirin","maxResults":3}` returned three rows in about four seconds, each with 13 fields: `chembl_id`, `preferred_name`, `molecule_type`, `max_phase`, `first_approval`, `molecular_formula`, `molecular_weight`, `alogp`, `canonical_smiles`, `inchi_key`, `molecule_url`, `source` and `scraped_at`. The first row was `CHEMBL25` ASPIRIN with formula `C9H8O4`, weight `180.16`, ALogP `1.31` and `max_phase` `4.0`.

What a run does and does not include:

- **Included:** one row per compound matching `pref_name__icontains=<query>`, or one row for a `CHEMBL<digits>` ID lookup, with normalized properties from the nested ChEMBL molecule JSON.
- **Not included:** bioactivity and assay values, mechanisms, indications, warnings, ATC classes, targets, synonyms and trade names. The Actor reads only `/chembl/api/data/molecule`.
- **Preferred names only:** the query is a substring match on `pref_name`, not on synonyms, brand names, targets or structures. `aspirin` matched 10 molecules in ChEMBL_37 on 2026-12-24.
- **Zero-match runs fail:** no `pref_name` match, an unknown `CHEMBL` ID or two unusable EBI hosts raise `ChEMBL returned no matching records` and end `FAILED`. There is no `no_results` sentinel row.
- **`max_phase` is a string:** approved compounds show `"4.0"`; parse to a float for comparisons. `first_approval` is an integer or null.
- **Nullable fields:** `canonical_smiles`, `inchi_key`, `molecular_weight`, `alogp`, `max_phase` and `first_approval` are null when ChEMBL has no value. Do not treat null as zero.
- **No pagination:** `maxResults` is sent as the API `limit` and is capped at 1000 per run. The Actor does not paginate beyond that.
- **Host fallback:** the Actor tries `www.ebi.ac.uk` first and `wwwdev.ebi.ac.uk` second. On 2026-12-24 both answered HTTP 200 with identical JSON.

## What is inside

| File | Contents |
| --- | --- |
| [skills/chembl-molecules-scraper/SKILL.md](skills/chembl-molecules-scraper/SKILL.md) | Skill instructions with YAML frontmatter (`name`, `description`, `license: MIT`), output fields, setup, cost rule, twelve verified limits and traps, quick start, inputs, workflow and attribution. |
| [skills/chembl-molecules-scraper/scripts/query_chembl_molecules.py](skills/chembl-molecules-scraper/scripts/query_chembl_molecules.py) | Standard-library CLI: validates query and `maxResults`, estimates cost, enforces a charge cap, calls the Apify REST API, applies local filters and sorting, and prints or saves JSON rows. |
| [skills/chembl-molecules-scraper/references/actor-inputs.md](skills/chembl-molecules-scraper/references/actor-inputs.md) | Actor input keys, defaults, limits, ChEMBL request mapping, host fallback, retries, empty-run behavior and dated live checks. |
| [skills/chembl-molecules-scraper/references/output-fields.md](skills/chembl-molecules-scraper/references/output-fields.md) | All 13 fields with source, normalization and null rules, dropped ChEMBL fields, failure behavior and sample rows. |
| [skills/chembl-molecules-scraper/references/chembl-data-notes.md](skills/chembl-molecules-scraper/references/chembl-data-notes.md) | ChEMBL search semantics, property notes, monitoring recipe, field limits and related Apify Actors. |
| [skills/chembl-molecules-scraper/examples/real-sample-output.json](skills/chembl-molecules-scraper/examples/real-sample-output.json) | Three rows returned by a live Actor run on 2026-12-22. |
| [skills/chembl-molecules-scraper/examples/input-aspirin.json](skills/chembl-molecules-scraper/examples/input-aspirin.json) | Runnable Actor input. |
| [scripts/generate_snapshot.py](scripts/generate_snapshot.py) | Refreshes `data/actor.json` from the public Apify Store API, selects the currently effective pricing record and fails on drift with `--check`. |
| [tests/test_skill.py](tests/test_skill.py) | Offline checks for frontmatter, prose hygiene, documented traps, field coverage, payload validation, cost caps, local filters, sorting, dry-run CLI, snapshot contract, sample rows and prohibited links. |

## Verify locally

```bash
python3 -m unittest discover -s tests -v
python3 scripts/generate_snapshot.py --check
```

The test suite is offline. `generate_snapshot.py --check` calls the public Apify Store API and confirms the committed metadata still matches the live Actor record, including the effective pricing model and tier prices.

## Data source and limits

The Actor calls the public ChEMBL Data Web Service at `https://www.ebi.ac.uk/chembl/api/data` (falling back to `https://wwwdev.ebi.ac.uk/chembl/api/data`). The data needs no ChEMBL key or login. Behaviors worth knowing before you rely on a result:

- `query` defaults to `aspirin`; a blank or non-string value falls back to `aspirin`.
- `pref_name__icontains` is a substring match on preferred names only.
- A `CHEMBL<digits>` query uses `/molecule/{ID}.json`; the `limit` input is not applied.
- `maxResults` is 1 to 1000 (default 3) and is sent as the API `limit`; the Actor does not paginate.
- Zero rows raise an error; there is no sentinel row.
- `molecule_properties` and `molecule_structures` may be missing; their fields become `null`.
- Live pricing on 2026-12-24 was tiered pay per event since 2026-08-02: `$0.002` per result and `$0.00005` per start on the Free plan.

## Attribution and live product

Built and maintained by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Run the Actor, read live pricing, or connect it through Apify MCP:

- Actor page: https://apify.com/benthepythondev/chembl-molecules-scraper
- MCP endpoint: https://mcp.apify.com/?tools=benthepythondev/chembl-molecules-scraper
- Apify Console API tokens: https://console.apify.com/account/integrations
- Related Apify Actors: [OpenFDA Drug Intelligence](https://apify.com/benthepythondev/openfda-drug-intelligence), [PubChem Compounds Scraper](https://apify.com/benthepythondev/pubchem-compounds-scraper), [PubMed Scraper](https://apify.com/benthepythondev/pubmed-scraper), [RxNorm Drug Scraper](https://apify.com/benthepythondev/rxnorm-drug-scraper), [UniProt Proteins Scraper](https://apify.com/benthepythondev/uniprot-proteins-scraper), [RCSB PDB Structures Scraper](https://apify.com/benthepythondev/rcsb-pdb-structures-scraper)
