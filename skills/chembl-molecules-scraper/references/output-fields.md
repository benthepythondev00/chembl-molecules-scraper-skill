# Output fields

Every matching compound becomes one JSON object in the default dataset. The mapping below comes from the ChEMBL API molecule JSON, the deployed build 1.0.3 source and the three rows in [../examples/real-sample-output.json](../examples/real-sample-output.json) (live run `En7eeoet6QggEeh1U`, dataset `3F1I715h6jmq4fQzy`, 2026-12-22).

| Field | Type | Source | Notes |
| --- | --- | --- | --- |
| `chembl_id` | string | `molecule_chembl_id` | ChEMBL molecule identifier such as `CHEMBL25`. Rows without an ID, preferred name or SMILES are skipped. |
| `preferred_name` | string or null | `pref_name` | ChEMBL preferred name, whitespace collapsed and HTML entities unescaped. Null when ChEMBL has no preferred name. |
| `molecule_type` | string or null | `molecule_type` | Typical values include `Small molecule`, `Protein`, `Antibody` and `Oligosaccharide`. |
| `max_phase` | string or null | `max_phase` | Highest clinical phase as ChEMBL returns it, usually `"4.0"` for approved drugs. Kept as a string. |
| `first_approval` | integer or null | `first_approval` | Year of first approval, e.g. `1950`. Null when not recorded. |
| `molecular_formula` | string or null | `molecule_properties.full_molformula` | Full molecular formula, e.g. `C9H8O4`. Null when the nested property block is missing. |
| `molecular_weight` | number or null | `molecule_properties.full_mwt` | Parsed from the API string to a float, e.g. `180.16`. Null when absent or unparseable. |
| `alogp` | number or null | `molecule_properties.alogp` | Parsed from the API string to a float, e.g. `1.31`. Null when absent or unparseable. |
| `canonical_smiles` | string or null | `molecule_structures.canonical_smiles` | Canonical SMILES string. Null for records without structures. |
| `inchi_key` | string or null | `molecule_structures.standard_inchi_key` | Standard InChI key. Null for records without structures. |
| `molecule_url` | string | Built from `chembl_id` | `https://www.ebi.ac.uk/chembl/explore/compound/{chembl_id}`. Null only when `chembl_id` is missing. |
| `source` | string | Generated | Always `ChEMBL`. |
| `scraped_at` | string | Generated | ISO 8601 UTC timestamp with `+00:00`, generated as each row is written. |

## Normalization rules

- **Text cleaning:** `clean()` unescapes HTML entities, replaces non-breaking spaces, collapses whitespace and returns `None` for an empty result.
- **Number parsing:** `number()` strips commas and converts numeric strings to `int` or `float`. Booleans, empty strings and unparseable values become `null`.
- **Missing nested blocks:** if `molecule_properties` or `molecule_structures` is absent or not an object, its fields become `null` and the row is still written when it has an ID, name or SMILES.
- **Deduplication:** rows are deduplicated by `chembl_id`, falling back to `canonical_smiles`, inside a run.
- **Ordering:** rows follow the order of the ChEMBL API `molecules` array (or the single record on an ID lookup), capped at `maxResults`.
- **ID lookup path:** a `CHEMBL<digits>` query returns the single molecule object from `/molecule/{ID}.json`; the `limit` input does not change that.

## What the Actor does not return

The Actor reads only the molecule record from `/chembl/api/data/molecule`. These ChEMBL fields and related datasets are not in the output:

- bioactivity values, assay results, activity types, units and confidence scores (ChEMBL `activity` endpoint)
- mechanism of action, drug mechanisms and action types
- indications, drug warnings, black box warnings and ATC classifications
- target records and target organisms (`target` endpoint)
- synonyms and trade names (`molecule_synonyms`)
- HBA, HBD, PSA, RO5 violations and other derived properties present in the raw molecule JSON
- HELM notation, cross references and molecule hierarchy

For those fields, call the ChEMBL API endpoints directly alongside this Actor, or combine it with another Apify Actor listed below.

## Failure behavior

A run with no matching preferred name, an unknown ChEMBL ID, or both EBI hosts unusable raises `ChEMBL returned no matching records` and ends `FAILED`. There is no `no_results` sentinel row and no successful empty dataset. Check the run log for `HTTP 500`, `non-JSON 200`, `Trying https://...` or `exhausted hosts` before retrying.

## Sample rows

[../examples/real-sample-output.json](../examples/real-sample-output.json) contains the three rows written by live run `En7eeoet6QggEeh1U` on 2026-12-22:

1. `CHEMBL25` ASPIRIN: `max_phase` `4.0`, `first_approval` `1950`, formula `C9H8O4`, weight `180.16`, ALogP `1.31`, SMILES `CC(=O)Oc1ccccc1C(=O)O`, InChI key `BSYNRYMUTXBXSQ-UHFFFAOYSA-N`.
2. `CHEMBL163612` PHENYLASPIRINATE: formula `C15H12O4`, weight `256.26`, ALogP `2.83`, no development phase or approval year recorded.
3. `CHEMBL499817` BROMOASPIRIN: formula `C9H7BrO4`, weight `259.05`, ALogP `1.69`, no development phase or approval year recorded.

The preferred-name substring `aspirin` matched 10 molecules in ChEMBL_37 on 2026-12-24; these three are the first page of that search. Treat them as a dated sample of the shape, not as a complete result set.
