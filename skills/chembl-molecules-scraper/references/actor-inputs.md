# Actor inputs

The [ChEMBL Molecules Scraper Actor](https://apify.com/benthepythondev/chembl-molecules-scraper) reads two optional input keys. Missing keys use the schema defaults (`query: "aspirin"`, `maxResults: 3`), and the source repeats those fallbacks.

| Key | Type | Default | Limit or behavior |
| --- | --- | --- | --- |
| `query` | string | `aspirin` | Preferred-name substring sent as `pref_name__icontains` to the ChEMBL API, or a value matching `^CHEMBL\d+$` (case-insensitive) for a direct `/molecule/{ID}.json` lookup. Trimmed; blank, null or a non-string value falls back to `aspirin`. |
| `maxResults` | integer | `3` | Schema range 1 to 1000. The source clamps to `max(1, min(1000, int(value or 3)))` and falls back to 3 when the value is not numeric. Sent as the API `limit` parameter and also used to cap the rows written to the dataset. |

## Request mapping

- Name search: `GET https://www.ebi.ac.uk/chembl/api/data/molecule.json?limit={maxResults}&pref_name__icontains={query}`.
- ID lookup: `GET https://www.ebi.ac.uk/chembl/api/data/molecule/{CHEMBL_ID}.json` with no query parameters and no `limit`.
- The same request paths are repeated on `https://wwwdev.ebi.ac.uk/chembl/api/data` when the production host fails or returns no usable rows.
- Unknown input keys are ignored. The Actor sends no ChEMBL API key, cookie or login.
- Each run writes at most `maxResults` rows to the default dataset and applies the per-result pay-per-event charge for each row actually written.

## Host fallback and retries

1. For each target, the Actor tries `www.ebi.ac.uk` first, then `wwwdev.ebi.ac.uk`.
2. Each request uses a 30 second timeout, follows redirects and sends `Accept: application/json`.
3. Transient statuses 408, 425, 429, 500, 502, 503 and 504, plus transport errors, are retried up to 3 attempts per host with waits of about 1.5, 3 and 4.5 seconds, giving up to 6 requests per host before moving on.
4. A 200 response is rejected when it is not JSON or the body does not parse as JSON.
5. A 404 on the ID path is not retried on the same host; the Actor falls through to the second host and then fails with no rows.

## Empty results and failures

- A zero-match name search makes the ChEMBL API answer `{"molecules": [], "page_meta": {... "total_count": 0}}` with HTTP 200. The Actor then tries the second host; if both are empty it raises `RuntimeError("ChEMBL returned no matching records. The production api/data host may be down; check the log and retry.")`.
- The run therefore ends `FAILED` with an explicit error, not a successful empty dataset and no `no_results` sentinel row.
- The same failure message appears when an unknown `CHEMBL<digits>` ID returns HTTP 404 on both hosts.
- The Actor checks `chembl_id`, `preferred_name` and `canonical_smiles` and skips a record only when all three are empty.

## Deduplication

Rows are deduplicated inside a run by `chembl_id` (falling back to `canonical_smiles`), so the same compound is written at most once. The loop stops once `maxResults` rows are collected.

## Verified live behavior (2026-12-22 and 2026-12-24)

- **Live run on build 1.0.3:** run `En7eeoet6QggEeh1U` on 2026-12-22 finished `SUCCEEDED` in about 4 seconds and wrote 3 rows to dataset `3F1I715h6jmq4fQzy`: `CHEMBL25` (ASPIRIN), `CHEMBL163612` (PHENYLASPIRINATE) and `CHEMBL499817` (BROMOASPIRIN). The rows match a `pref_name__icontains=aspirin` query with `maxResults: 3`.
- **ChEMBL API probe on 2026-12-24:** `molecule.json?pref_name__icontains=aspirin&limit=3` answered HTTP 200 with identical 17,623-byte JSON from both `www.ebi.ac.uk` and `wwwdev.ebi.ac.uk`, with the same three compounds and `page_meta.total_count` 10.
- **ID lookup probe on 2026-12-24:** `molecule/CHEMBL25.json` answered HTTP 200 with `pref_name` ASPIRIN, `max_phase` `"4.0"`, `first_approval` `1950`, `full_molformula` `C9H8O4`, `full_mwt` `"180.16"`, `alogp` `"1.31"`, `canonical_smiles` `CC(=O)Oc1ccccc1C(=O)O` and `standard_inchi_key` `BSYNRYMUTXBXSQ-UHFFFAOYSA-N`.
- **Missing ID probe on 2026-12-24:** `molecule/CHEMBL999999999999.json` answered HTTP 404 with an empty body.
- **No-match probe on 2026-12-24:** `pref_name__icontains=zzzzqqqnoresult998877xyz&limit=3` answered HTTP 200 with `molecules: []` and `total_count: 0`.
- **Historical host outage:** the 2026-08-18 repair record notes that the production `www.ebi.ac.uk` host was returning HTTP 500 HTML error pages while `wwwdev.ebi.ac.uk` still served ChEMBL_37 JSON; build 1.0.3 added the second host.
- **ChEMBL status on 2026-12-24:** `/chembl/api/data/status.json` reported `chembl_db_version` `ChEMBL_37`, release date `2026-05-01`, status `UP`, 2,921,148 distinct compounds, 24,527,044 activities and 18,552 targets.

## Pricing note

The live Store record on 2026-12-24 has tiered pay-per-event pricing effective 2026-08-02T09:42:00.000Z: `apify-actor-start` at `$0.00005` Free, `$0.000045` Bronze, `$0.0000425` Silver, `$0.00004` Gold; `apify-default-dataset-item` at `$0.002` Free, `$0.0018` Bronze, `$0.0017` Silver, `$0.0016` Gold. The live page shows `from $1.60 / 1,000 results`. An earlier flat record from 2026-07-15 had `$0.00005` and `$0.002`.

The bundled CLI defaults `maxTotalChargeUsd` to `maxResults * $0.002 + $0.00005` so the cap is safe on the Free plan and therefore on every plan. The cap always goes in the URL query string.
