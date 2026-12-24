# ChEMBL data notes

The [ChEMBL Molecules Scraper Actor](https://apify.com/benthepythondev/chembl-molecules-scraper) reads the public ChEMBL Data Web Service published by EMBL-EBI. It needs no ChEMBL account, API key or browser session. On 2026-12-24 the service reported `ChEMBL_37` (release date 2026-05-01) with status `UP`, 2,921,148 distinct compounds, 24,527,044 activities, 18,552 targets and 101,100 publications.

## Search semantics

- **Preferred-name search:** the Actor sends `pref_name__icontains=<query>` to `/chembl/api/data/molecule.json`. This is a case-insensitive substring match on the preferred name field only. It does not search synonyms, trade names, targets, indications or chemical structures.
- **ChEMBL ID lookup:** a query matching `^CHEMBL\d+$` (case-insensitive) is uppercased and fetched from `/chembl/api/data/molecule/{CHEMBL_ID}.json` (for example `CHEMBL25` for ASPIRIN). Use this when you already know the exact compound.
- **Substring breadth:** `aspirin` returned 10 molecules in ChEMBL_37 on 2026-12-24: `ASPIRIN`, `PHENYLASPIRINATE`, `BROMOASPIRIN`, `DIASPIRIN`, `ASPIRIN DL-LYSINE`, `ASPIRIN EUGENOL ESTER`, `CARBASPIRIN CALCIUM`, `CARBASPIRIN`, `ASPIRIN TRELAMINE` and `ASPIRIN TRELAMINE HYDROCHLORIDE`. Use a narrower name or the ID when you expect one result.
- **No query:** omitting `query` or passing a blank value falls back to `aspirin`.
- **Limit:** `maxResults` is sent as the API `limit` parameter. The Actor does not paginate; request up to 1000 rows in one run and filter locally, or make several targeted runs.

## Molecule property notes

- `molecular_weight` is the full molecular weight from `molecule_properties.full_mwt`; it is a float or null. It is a computed property, not an experimentally measured mass.
- `alogp` is the ALogP value from `molecule_properties.alogp`; it is a float or null and describes lipophilicity.
- `max_phase` is a string indicating the highest clinical development phase recorded in ChEMBL, with `4.0` for approved drugs. It is not a regulatory status field and does not prove approval in any particular country.
- `first_approval` is the earliest approval year recorded by ChEMBL and is null for many approved compounds; do not treat a null as "not approved".
- `canonical_smiles` and `inchi_key` identify the structure. Biologics, mixtures and some records have no structure and return null for both.
- `molecule_url` points to ChEMBL Explore where you can inspect the raw record, properties and linked bioactivity.

## Monitoring recipe

1. Save a small set of preferred-name queries or a list of ChEMBL IDs, one Apify Task per query group with a capped `maxResults`.
2. Schedule the Task daily or weekly and keep each dataset.
3. Join runs on `chembl_id` and compare `max_phase`, `first_approval`, `molecular_weight`, `alogp`, `canonical_smiles` and `inchi_key`.
4. Alert on new `chembl_id` values for a therapeutic name fragment, or on phase changes for tracked IDs.
5. Keep `molecule_url` and `scraped_at` with each row so a change can be checked against the ChEMBL record.

Because a zero-match run fails instead of returning an empty dataset, a scheduled Task will show a failed run when a query has no `pref_name` match. Treat that failure as zero matches only after checking the run log; adjust the query or use a `CHEMBL` ID.

## Field limits by task

| Task | This Actor's rows | What to do |
| --- | --- | --- |
| Compound metadata and property tables | Good fit | Filter locally by weight, ALogP, phase or approval year; key on `chembl_id`. |
| Approved drug discovery | Good fit | Use `--approved` or `--min-phase 4`. |
| Structure lookups and chemistry pipelines | Good fit | Use `canonical_smiles` and `inchi_key`; handle null for biologics. |
| Name fragment discovery | Good fit | `pref_name__icontains` returns all matching preferred names up to `maxResults`. |
| Bioactivity and assay datasets | Not included | Use the ChEMBL `activity` endpoint or another Actor. |
| Targets, mechanisms, indications, warnings | Not included | Use the ChEMBL `mechanism`, `indication`, `drug_warning` and `target` endpoints. |
| Synonyms and brand names | Not included | Use the ChEMBL `molecule_synonyms` endpoint. |
| More than 1000 compounds in one run | Partial | The Actor caps a run at 1000 rows and does not paginate; split into narrower queries. |

## Use and limits

ChEMBL is an open EMBL-EBI data resource. Preserve the ChEMBL `molecule_url` and source attribution when you reuse rows, check EMBL-EBI's current terms for redistribution, and do not present these rows as medical, prescribing or regulatory advice. Compound records are research data and change between releases. Confirm structures, properties and approval claims against the authoritative ChEMBL record before a safety, legal or scientific decision.

The Actor retries transient EBI errors and falls back between two EBI hosts, but it cannot guarantee the upstream service is available or that every record is complete. Scheduled users should monitor failed runs and keep the source identifier so changed rows can be reconciled.

## Related Apify Actors

These same-publisher Actors cover the neighboring datasets this Actor does not return and were reachable on 2026-12-24:

- [OpenFDA Drug Intelligence](https://apify.com/benthepythondev/openfda-drug-intelligence): FDA adverse events, recalls, labels, device events and food recalls.
- [PubChem Compounds Scraper](https://apify.com/benthepythondev/pubchem-compounds-scraper): PubChem compound records.
- [PubMed Scraper](https://apify.com/benthepythondev/pubmed-scraper): PubMed literature records.
- [RxNorm Drug Scraper](https://apify.com/benthepythondev/rxnorm-drug-scraper): RxNorm drug names and identifiers.
- [UniProt Proteins Scraper](https://apify.com/benthepythondev/uniprot-proteins-scraper): UniProt protein entries.
- [RCSB PDB Structures Scraper](https://apify.com/benthepythondev/rcsb-pdb-structures-scraper): RCSB PDB structure records.
