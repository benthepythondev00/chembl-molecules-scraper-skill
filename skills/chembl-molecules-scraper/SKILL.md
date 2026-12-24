---
name: chembl-molecules-scraper
description: Search ChEMBL compounds by preferred name or ChEMBL ID through the ChEMBL Molecules Scraper Apify Actor and return structured rows with ChEMBL ID, preferred name, molecule type, development phase, first approval year, molecular formula, molecular weight, ALogP, canonical SMILES, InChI key and source URL. Use for drug-discovery research, cheminformatics catalogues, compound property lookups, repurposing screens, medicinal chemistry datasets and ChEMBL exports.
license: MIT
---

# ChEMBL Molecules Scraper

## What this skill does

ChEMBL Molecules Scraper turns a preferred-name search or a ChEMBL ID lookup into one flat row per compound: the ChEMBL ID, preferred name, molecule type, development phase (`max_phase`), first approval year, molecular formula, molecular weight, ALogP, canonical SMILES, InChI key and a ChEMBL explore URL.

It reads the public [ChEMBL Data Web Service](https://www.ebi.ac.uk/chembl/api/data/status.json) at EMBL-EBI through the [ChEMBL Molecules Scraper Apify Actor](https://apify.com/benthepythondev/chembl-molecules-scraper). No ChEMBL account, API key or login is needed. The Actor tries the production EBI host first, retries transient errors, falls back to the EBI `wwwdev` host and normalizes the nested ChEMBL molecule JSON into flat rows.

Use it when a task asks for compound metadata, ChEMBL IDs, molecule properties, approved drug phases, canonical SMILES or InChI keys, or a clean compound table for a research pipeline. The Actor returns the compound record only: it does not return bioactivity values, target lists, indications, mechanisms, patents or full assay tables.

## Output fields

| Field | Type | Meaning | Example |
| --- | --- | --- | --- |
| `chembl_id` | string | ChEMBL molecule identifier | `CHEMBL25` |
| `preferred_name` | string or null | ChEMBL preferred name (`pref_name`) | `ASPIRIN` |
| `molecule_type` | string or null | ChEMBL molecule type | `Small molecule` |
| `max_phase` | string or null | Highest clinical development phase, returned as a string such as `"4.0"` | `4.0` |
| `first_approval` | integer or null | Year of first approval when ChEMBL records one | `1950` |
| `molecular_formula` | string or null | Full molecular formula | `C9H8O4` |
| `molecular_weight` | number or null | Full molecular weight parsed to a float | `180.16` |
| `alogp` | number or null | ALogP value parsed to a float | `1.31` |
| `canonical_smiles` | string or null | Canonical SMILES structure string | `CC(=O)Oc1ccccc1C(=O)O` |
| `inchi_key` | string or null | Standard InChI key | `BSYNRYMUTXBXSQ-UHFFFAOYSA-N` |
| `molecule_url` | string | ChEMBL explore page for the compound | `https://www.ebi.ac.uk/chembl/explore/compound/CHEMBL25` |
| `source` | string | Always `ChEMBL` | `ChEMBL` |
| `scraped_at` | string | ISO 8601 UTC timestamp generated per row | `2026-12-22T08:25:28.699486+00:00` |

Full source mapping and null rules are in [references/output-fields.md](references/output-fields.md).

## Setup

1. Get an Apify API token from [Apify Console](https://console.apify.com/account/integrations) and export it as `APIFY_TOKEN`, or sign in with the Apify CLI (`apify login`).
2. Install this skill:

```bash
npx skills add benthepythondev00/chembl-molecules-scraper-skill --skill chembl-molecules-scraper -y
```

3. Or connect to the Actor directly through the Apify MCP server:

`https://mcp.apify.com/?tools=benthepythondev/chembl-molecules-scraper`

## Cost rule

Pricing checked against the live Store record on 2026-12-24 is tiered pay-per-event since 2026-08-02T09:42:00Z: `$0.002` per returned compound on the Apify Free plan (`$2.00` per 1,000) plus `$0.00005` per Actor Start event at 512 MB. Paid plans pay less: Bronze `$0.0018` per compound and `$0.000045` per start, Silver `$0.0017` and `$0.0000425`, Gold `$0.0016` and `$0.00004`. The live Actor page shows `from $1.60 / 1,000 results`. State the estimated cost before the first run and keep a `maxTotalChargeUsd` cap. The bundled CLI defaults the cap to `maxResults * $0.002 + $0.00005`: `$0.00605` for 3 rows, `$0.02005` for 10, `$0.20005` for 100 and `$2.00005` for 1,000. A run that returns zero rows fails before any result event is written.

## Verified input limits and traps

Checked against the deployed build 1.0.3, live Store record and live ChEMBL_37 API on 2026-12-22 and 2026-12-24:

1. **Default input returns 3 aspirin-family rows.** The schema defaults are `query: "aspirin"` and `maxResults: 3`; a blank or missing `query` falls back to `aspirin` in the source. On 2026-12-22 a live run (run `En7eeoet6QggEeh1U`, build 1.0.3) returned 3 rows in about 4 seconds.
2. **`query` matches preferred names only.** The Actor sends `pref_name__icontains=<query>` to the ChEMBL API, so `aspirin` returned 10 molecules in ChEMBL_37: `ASPIRIN`, `PHENYLASPIRINATE`, `BROMOASPIRIN` and seven more. It does not search synonyms, brand names, targets, indications, SMILES or InChI keys. For one exact compound, pass its ChEMBL ID or narrow the name.
3. **A `CHEMBL<digits>` value takes the ID lookup path.** A query matching `^CHEMBL\d+$` (case-insensitive) is uppercased and fetched from `/molecule/{CHEMBL_ID}.json`. An unknown ID returns HTTP 404 from upstream and the run fails with `returned no matching records`. The `limit` input is not applied on this path.
4. **`maxResults` is 1 to 1000.** The schema enforces the range and the source clamps to 1 to 1000, falling back to 3 for a non-numeric value. It is sent as the ChEMBL API `limit` parameter; the Actor does not paginate, so one run returns at most the requested count.
5. **`max_phase` is a string, `first_approval` is an integer.** Approved compounds show `max_phase: "4.0"`; unapproved or unrecorded compounds show `null` for both. Parse `max_phase` to a float before numeric comparisons.
6. **Some chemical fields are null.** `canonical_smiles` and `inchi_key` are null for records without structures (for example some biologics or mixtures), and `molecular_weight` and `alogp` are null when ChEMBL has no property value. Never treat null as zero.
7. **Zero matches fail the run.** Unlike an empty-dataset Actor, this Actor raises `ChEMBL returned no matching records` when both hosts yield no rows. A failed run with that message means no `pref_name` match or both EBI hosts were unusable; check the run log before retrying.
8. **Host fallback is built in.** The Actor tries `www.ebi.ac.uk/chembl/api/data` first, then `wwwdev.ebi.ac.uk/chembl/api/data`, with 3 attempts per host on HTTP 408, 425, 429, 500, 502, 503, 504 and transport errors, a 30 second timeout per request and a non-JSON 200 guard. On 2026-08-18 the production host returned HTTP 500 HTML and `wwwdev` served ChEMBL_37; on 2026-12-24 both hosts returned HTTP 200 with identical JSON.
9. **Live ChEMBL release on 2026-12-24 is ChEMBL_37** (release date 2026-05-01, status `UP`, 2,921,148 distinct compounds, 24,527,044 activities, 18,552 targets per `/chembl/api/data/status.json`).
10. **`molecule_url` is the traceability key.** It points to `https://www.ebi.ac.uk/chembl/explore/compound/{chembl_id}`. Keep it beside every row so a downstream decision can be checked against ChEMBL.
11. **Rows are deduplicated within a run.** The Actor drops duplicate `chembl_id` or `canonical_smiles` values before writing the dataset.
12. **The source README quotes the Free-plan rate.** The live record is tiered since 2026-08-02; the bundled CLI caps at the Free-plan rate so the cap is safe on every plan.

## Quick start with the bundled script

The script uses only the Python standard library.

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

Look up one compound by ChEMBL ID and filter locally by properties:

```bash
python3 skills/chembl-molecules-scraper/scripts/query_chembl_molecules.py \
  --query "CHEMBL25" --max-results 1
```

```bash
python3 skills/chembl-molecules-scraper/scripts/query_chembl_molecules.py \
  --query "statin" --max-results 50 --approved --min-weight 300 --max-alogp 5 --has-smiles --sort approval
```

Useful flags: `--query` (default `aspirin`), `--max-results` (1 to 1000, default 3), `--contains`, `--molecule-type`, `--approved`, `--min-phase`, `--min-weight`, `--max-weight`, `--min-alogp`, `--max-alogp`, `--approval-after`, `--approval-before`, `--has-smiles`, `--sort` (`name`, `weight`, `weight-desc`, `alogp`, `alogp-desc`, `phase`, `approval`), `--max-charge-usd`, `--timeout`, `--output`, `--token`. Local filters only inspect the rows the Actor returned; they do not change the ChEMBL query or the cost.

## Actor inputs

The Actor reads two optional keys from its input schema (see [references/actor-inputs.md](references/actor-inputs.md)):

| Key | Type | Default | Notes |
| --- | --- | --- | --- |
| `query` | string | `aspirin` | Preferred-name substring (`pref_name__icontains`) or a `CHEMBL<digits>` ID for an exact lookup. Blank falls back to `aspirin` in the source. |
| `maxResults` | integer | `3` | 1 to 1000. Sent as the ChEMBL API `limit`; the run returns at most this many rows. |

Direct synchronous API example:

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/benthepythondev~chembl-molecules-scraper/run-sync-get-dataset-items?timeout=300&maxTotalChargeUsd=0.00605" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query":"aspirin","maxResults":3}'
```

The `maxTotalChargeUsd` cap goes in the URL query string, never in the JSON body.

## Workflow

1. Pick the query: a preferred-name fragment for discovery, or a `CHEMBL<digits>` ID for one compound.
2. Estimate cost with the Free-plan formula and set `maxResults` close to what the task needs.
3. Run the bundled script or the Actor with a `maxTotalChargeUsd` cap.
4. Filter and sort locally by phase, weight, ALogP, approval year, molecule type or SMILES presence.
5. Keep `chembl_id`, `molecule_url` and `scraped_at` with each row, and verify structures or approval claims against ChEMBL before a scientific, legal or safety decision.

## References

- [references/actor-inputs.md](references/actor-inputs.md): input keys, request mapping, host fallback, retry rules, cap math and dated live checks.
- [references/output-fields.md](references/output-fields.md): all 13 fields with source mapping, types, null rules, dropped fields and sample rows.
- [references/chembl-data-notes.md](references/chembl-data-notes.md): ChEMBL search semantics, property notes, monitoring recipe, field limits and related Apify Actors.
- [examples/input-aspirin.json](examples/input-aspirin.json): runnable input.
- [examples/real-sample-output.json](examples/real-sample-output.json): three rows from a live Actor run on 2026-12-22.

## Attribution

Built by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Live Actor, pricing and input schema: [ChEMBL Molecules Scraper on Apify](https://apify.com/benthepythondev/chembl-molecules-scraper). Related Apify Actors: [OpenFDA Drug Intelligence](https://apify.com/benthepythondev/openfda-drug-intelligence), [PubChem Compounds Scraper](https://apify.com/benthepythondev/pubchem-compounds-scraper), [PubMed Scraper](https://apify.com/benthepythondev/pubmed-scraper), [RxNorm Drug Scraper](https://apify.com/benthepythondev/rxnorm-drug-scraper), [UniProt Proteins Scraper](https://apify.com/benthepythondev/uniprot-proteins-scraper), [RCSB PDB Structures Scraper](https://apify.com/benthepythondev/rcsb-pdb-structures-scraper).
