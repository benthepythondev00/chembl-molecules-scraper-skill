"""Offline tests for the ChEMBL Molecules Scraper agent skill package."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "chembl-molecules-scraper"
SKILL_MD = SKILL_DIR / "SKILL.md"
SCRIPT = SKILL_DIR / "scripts" / "query_chembl_molecules.py"
ACTOR_URL = "https://apify.com/benthepythondev/chembl-molecules-scraper"
MCP_URL = "https://mcp.apify.com/?tools=benthepythondev/chembl-molecules-scraper"
REQUIRED_FIELDS = {
    "chembl_id",
    "preferred_name",
    "molecule_type",
    "max_phase",
    "first_approval",
    "molecular_formula",
    "molecular_weight",
    "alogp",
    "canonical_smiles",
    "inchi_key",
    "molecule_url",
    "source",
    "scraped_at",
}

sys.path.insert(0, str(SKILL_DIR / "scripts"))
sys.path.insert(0, str(ROOT / "scripts"))
import query_chembl_molecules as q  # noqa: E402
import generate_snapshot as gs  # noqa: E402


class FrontmatterTests(unittest.TestCase):
    def setUp(self):
        self.text = SKILL_MD.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", self.text, re.S)
        self.assertIsNotNone(m, "SKILL.md must start with YAML frontmatter")
        self.meta = {}
        for line in m.group(1).splitlines():
            key, _, value = line.partition(":")
            self.meta[key.strip()] = value.strip()
        self.body = m.group(2)

    def test_name_format(self):
        self.assertEqual(self.meta.get("name"), "chembl-molecules-scraper")
        self.assertRegex(self.meta["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(self.meta["name"]), 64)

    def test_description(self):
        desc = self.meta.get("description", "")
        self.assertTrue(20 <= len(desc) <= 1024, len(desc))
        for word in ("ChEMBL", "compound", "SMILES", "Apify"):
            self.assertIn(word, desc)

    def test_license(self):
        self.assertEqual(self.meta.get("license"), "MIT")
        self.assertIn("MIT License", (ROOT / "LICENSE").read_text(encoding="utf-8"))

    def test_progressive_disclosure(self):
        self.assertLess(len(self.text.splitlines()), 220)
        self.assertIn("references/actor-inputs.md", self.body)
        self.assertIn("references/output-fields.md", self.body)
        self.assertIn("references/chembl-data-notes.md", self.body)
        self.assertIn("examples/real-sample-output.json", self.body)
        self.assertIn("examples/input-aspirin.json", self.body)

    def test_public_prose_hygiene(self):
        for path in [
            SKILL_MD,
            ROOT / "README.md",
            ROOT / "llms.txt",
            SKILL_DIR / "references" / "actor-inputs.md",
            SKILL_DIR / "references" / "output-fields.md",
            SKILL_DIR / "references" / "chembl-data-notes.md",
        ]:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, f"em dash in {path.name}")
            self.assertNotIn("\u2013", text, f"en dash in {path.name}")
            low = text.lower()
            for bad in ("github.io", "stripe.com", "gumroad", "rapidapi",
                        "paypal.com", "api.market", "whop.com"):
                self.assertNotIn(bad, low, f"{bad} in {path.name}")

    def test_attribution_and_cost(self):
        self.assertIn(ACTOR_URL, self.text)
        self.assertIn(MCP_URL, self.text)
        self.assertIn("0.002", self.text)
        self.assertIn("0.00005", self.text)
        self.assertIn("maxTotalChargeUsd", self.text)
        self.assertIn("2026-12-24", self.text)
        self.assertIn("maxResults", self.text)
        self.assertIn("query", self.text)
        self.assertIn("CHEMBL25", self.text)
        self.assertIn("from $1.60 / 1,000", self.text)

    def test_documented_input_traps(self):
        refs = (SKILL_DIR / "references" / "actor-inputs.md").read_text(encoding="utf-8")
        notes = (SKILL_DIR / "references" / "chembl-data-notes.md").read_text(encoding="utf-8")
        out = (SKILL_DIR / "references" / "output-fields.md").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for text in (self.body, refs, readme):
            self.assertIn("maxResults", text)
            self.assertIn("pref_name__icontains", text)
            self.assertIn("wwwdev.ebi.ac.uk", text)
        self.assertIn("ChEMBL returned no matching records", refs)
        self.assertIn("HTTP 404", refs)
        self.assertIn("1000", refs)
        self.assertIn("ChEMBL_37", refs)
        self.assertIn("CHEMBL25", notes)
        self.assertIn("no_results", out)
        self.assertIn("max_phase", out)
        self.assertIn("null", out)

    def test_output_field_table_covers_all_fields(self):
        out = (SKILL_DIR / "references" / "output-fields.md").read_text(encoding="utf-8")
        skill = self.body
        for field in REQUIRED_FIELDS:
            self.assertIn(f"`{field}`", out, field)
            self.assertIn(f"`{field}`", skill, field)


class ScriptTests(unittest.TestCase):
    def args(self, **over):
        base = dict(
            query="aspirin", max_results=10, max_charge_usd=None,
            contains="", molecule_type="", approved=False, min_phase=None,
            min_weight=None, max_weight=None, min_alogp=None, max_alogp=None,
            approval_after=None, approval_before=None, has_smiles=False,
            sort="", timeout=300, token=None, dry_run=True, output=None,
        )
        base.update(over)
        return argparse.Namespace(**base)

    def test_payload_and_validation(self):
        self.assertEqual(q.build_payload(self.args()), {
            "query": "aspirin",
            "maxResults": 10,
        })
        self.assertEqual(q.build_payload(self.args(query="  CHEMBL25  ", max_results=1)), {
            "query": "CHEMBL25",
            "maxResults": 1,
        })
        self.assertEqual(q.build_payload(self.args(query="aspirin", max_results=1000)), {
            "query": "aspirin",
            "maxResults": 1000,
        })
        for bad in (
            dict(query=""),
            dict(query="   "),
            dict(max_results=0),
            dict(max_results=1001),
            dict(min_weight=500, max_weight=100),
            dict(min_alogp=5, max_alogp=1),
            dict(approval_after=2020, approval_before=2010),
        ):
            with self.assertRaises(ValueError, msg=str(bad)):
                q.build_payload(self.args(**bad))

    def test_cost_cap(self):
        self.assertEqual(q.cost_cap({"maxResults": 1}, None), 0.00205)
        self.assertEqual(q.cost_cap({"maxResults": 3}, None), 0.00605)
        self.assertEqual(q.cost_cap({"maxResults": 10}, None), 0.02005)
        self.assertEqual(q.cost_cap({"maxResults": 100}, None), 0.20005)
        self.assertEqual(q.cost_cap({"maxResults": 1000}, None), 2.00005)
        self.assertEqual(q.cost_cap({"maxResults": 10}, 0.05), 0.05)
        with self.assertRaises(ValueError):
            q.cost_cap({"maxResults": 10}, 0)
        with self.assertRaises(ValueError):
            q.cost_cap({"maxResults": 10}, -1)

    def test_dry_run_cli(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--query", "aspirin", "--max-results", "5", "--dry-run"],
            capture_output=True, text=True, check=True,
        )
        out = json.loads(proc.stdout)
        self.assertTrue(out["dry_run"])
        self.assertEqual(out["body"], {"query": "aspirin", "maxResults": 5})
        self.assertEqual(out["max_total_charge_usd"], 0.01005)
        self.assertEqual(out["estimated_cost_usd"], 0.01005)
        self.assertNotIn("APIFY_TOKEN=", proc.stdout)
        self.assertNotIn("Bearer ey", proc.stdout)
        self.assertIn("Free plan", out["pricing_note"])
        self.assertIn("from $1.60 / 1,000", out["pricing_note"])

    def test_dry_run_cli_with_filters(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--query", "CHEMBL25", "--max-results", "3",
             "--contains", "acid", "--molecule-type", "Small molecule", "--approved",
             "--min-phase", "3", "--min-weight", "100", "--max-weight", "500",
             "--min-alogp", "0", "--max-alogp", "5", "--approval-after", "1950",
             "--approval-before", "2026", "--has-smiles", "--sort", "weight", "--dry-run"],
            capture_output=True, text=True, check=True,
        )
        out = json.loads(proc.stdout)
        self.assertEqual(out["body"], {"query": "CHEMBL25", "maxResults": 3})
        self.assertEqual(out["max_total_charge_usd"], 0.00605)
        lf = out["local_filters"]
        self.assertEqual(lf["contains"], "acid")
        self.assertEqual(lf["molecule_type"], "Small molecule")
        self.assertEqual(lf["min_phase"], 3.0)
        self.assertTrue(lf["approved"])
        self.assertEqual(lf["min_weight"], 100.0)
        self.assertEqual(lf["max_weight"], 500.0)
        self.assertEqual(lf["min_alogp"], 0.0)
        self.assertEqual(lf["max_alogp"], 5.0)
        self.assertEqual(lf["approval_after"], 1950)
        self.assertEqual(lf["approval_before"], 2026)
        self.assertTrue(lf["has_smiles"])
        self.assertEqual(lf["sort"], "weight")

    def test_empty_query_cli(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--query", "   ", "--dry-run"],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("non-empty", proc.stderr)

    def test_invalid_options_cli(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--query", "aspirin", "--max-results", "1001", "--dry-run"],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("between 1 and 1000", proc.stderr)

        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--query", "aspirin",
             "--min-weight", "500", "--max-weight", "100", "--dry-run"],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("min-weight", proc.stderr)

        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--query", "aspirin", "--sort", "bogus", "--dry-run"],
            capture_output=True, text=True,
        )
        self.assertNotEqual(proc.returncode, 0)

    def test_missing_token_exits_2(self):
        env = {k: v for k, v in os.environ.items() if k != "APIFY_TOKEN"}
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--query", "aspirin", "--max-results", "1"],
            capture_output=True, text=True, env=env,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("APIFY_TOKEN", proc.stderr)

    def test_local_filters(self):
        rows = [
            {"chembl_id": "CHEMBL25", "preferred_name": "ASPIRIN",
             "molecule_type": "Small molecule", "max_phase": "4.0", "first_approval": 1950,
             "molecular_formula": "C9H8O4", "molecular_weight": 180.16, "alogp": 1.31,
             "canonical_smiles": "CC(=O)Oc1ccccc1C(=O)O", "inchi_key": "KEY25"},
            {"chembl_id": "CHEMBL163612", "preferred_name": "PHENYLASPIRINATE",
             "molecule_type": "Small molecule", "max_phase": None, "first_approval": None,
             "molecular_formula": "C15H12O4", "molecular_weight": 256.26, "alogp": 2.83,
             "canonical_smiles": "CC(=O)Oc1ccccc1C(=O)Oc1ccccc1", "inchi_key": "KEY163612"},
            {"chembl_id": "CHEMBL900", "preferred_name": "BIG PROTEIN",
             "molecule_type": "Protein", "max_phase": "2.0", "first_approval": 2020,
             "molecular_formula": None, "molecular_weight": 900.5, "alogp": None,
             "canonical_smiles": None, "inchi_key": None},
            {"chembl_id": "CHEMBL901", "preferred_name": None,
             "molecule_type": "Small molecule", "max_phase": "1.0", "first_approval": 2010,
             "molecular_formula": "C", "molecular_weight": None, "alogp": 5.5,
             "canonical_smiles": "C", "inchi_key": "KEY901"},
        ]
        ids = lambda kept: [r["chembl_id"] for r in kept]
        self.assertEqual(ids(q.local_filters(rows, contains="aspirin")),
                         ["CHEMBL25", "CHEMBL163612"])
        self.assertEqual(ids(q.local_filters(rows, molecule_type="protein")), ["CHEMBL900"])
        self.assertEqual(ids(q.local_filters(rows, approved=True)), ["CHEMBL25"])
        self.assertEqual(ids(q.local_filters(rows, min_phase=2.0)), ["CHEMBL25", "CHEMBL900"])
        self.assertEqual(ids(q.local_filters(rows, min_weight=200, max_weight=500)),
                         ["CHEMBL163612"])
        self.assertEqual(ids(q.local_filters(rows, min_alogp=2.0, max_alogp=3.0)),
                         ["CHEMBL163612"])
        self.assertEqual(ids(q.local_filters(rows, approval_after=1950, approval_before=2010)),
                         ["CHEMBL25", "CHEMBL901"])
        self.assertEqual(ids(q.local_filters(rows, has_smiles=True)),
                         ["CHEMBL25", "CHEMBL163612", "CHEMBL901"])
        self.assertEqual(ids(q.local_filters(rows, sort="name")),
                         ["CHEMBL25", "CHEMBL900", "CHEMBL163612", "CHEMBL901"])
        self.assertEqual(ids(q.local_filters(rows, sort="weight")),
                         ["CHEMBL25", "CHEMBL163612", "CHEMBL900", "CHEMBL901"])
        self.assertEqual(ids(q.local_filters(rows, sort="weight-desc")),
                         ["CHEMBL900", "CHEMBL163612", "CHEMBL25", "CHEMBL901"])
        self.assertEqual(ids(q.local_filters(rows, sort="alogp")),
                         ["CHEMBL25", "CHEMBL163612", "CHEMBL901", "CHEMBL900"])
        self.assertEqual(ids(q.local_filters(rows, sort="alogp-desc")),
                         ["CHEMBL901", "CHEMBL163612", "CHEMBL25", "CHEMBL900"])
        self.assertEqual(ids(q.local_filters(rows, sort="phase")),
                         ["CHEMBL25", "CHEMBL900", "CHEMBL901", "CHEMBL163612"])
        self.assertEqual(ids(q.local_filters(rows, sort="approval")),
                         ["CHEMBL900", "CHEMBL901", "CHEMBL25", "CHEMBL163612"])
        self.assertEqual(q.local_filters(rows, contains="no-such-text"), [])


class BundleTests(unittest.TestCase):
    def test_snapshot_contract(self):
        snap = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snap["actor"], "benthepythondev/chembl-molecules-scraper")
        self.assertEqual(snap["store_url"], ACTOR_URL)
        self.assertEqual(snap["actor_id"], "MIELgabGvrMq0u8fQ")
        self.assertEqual(snap["name"], "chembl-molecules-scraper")
        self.assertEqual(snap["mcp_url"], MCP_URL)
        self.assertEqual(snap["pricing_model"], "PAY_PER_EVENT")
        self.assertTrue(snap["pricing_effective_since"].startswith("2026-08-02"))
        events = {e["event"]: e for e in snap["pricing_events"]}
        self.assertEqual(events["apify-actor-start"]["price_usd"], 5e-05)
        self.assertEqual(events["apify-default-dataset-item"]["price_usd"], 0.002)
        self.assertEqual(events["apify-default-dataset-item"]["tiers_usd"], {
            "FREE": 0.002, "BRONZE": 0.0018, "SILVER": 0.0017, "GOLD": 0.0016,
        })
        self.assertIn("ChEMBL", snap["title"])
        self.assertIn("DEVELOPER_TOOLS", snap["categories"])

    def test_effective_pricing_picks_latest_started_entry(self):
        infos = [
            {"pricingModel": "PAY_PER_EVENT", "startedAt": "2026-07-15T11:00:52.186Z",
             "pricingPerEvent": {"actorChargeEvents": {
                 "apify-default-dataset-item": {"eventPriceUsd": 0.002},
                 "apify-actor-start": {"eventPriceUsd": 0.00005},
             }}},
            {"pricingModel": "PAY_PER_EVENT", "startedAt": "2026-08-02T09:42:00.000Z",
             "pricingPerEvent": {"actorChargeEvents": {
                 "apify-default-dataset-item": {"eventTieredPricingUsd": {
                     "FREE": {"tieredEventPriceUsd": 0.002},
                     "GOLD": {"tieredEventPriceUsd": 0.0016}}},
             }}},
            {"pricingModel": "FREE", "startedAt": "2099-01-01T00:00:00.000Z"},
        ]
        info = gs.effective_pricing_info(infos)
        self.assertEqual(info["startedAt"], "2026-08-02T09:42:00.000Z")
        self.assertIsNone(gs.effective_pricing_info([]))

    def test_sample_output(self):
        rows = json.loads(
            (SKILL_DIR / "examples" / "real-sample-output.json").read_text(encoding="utf-8")
        )
        self.assertEqual(len(rows), 3)
        for row in rows:
            self.assertEqual(set(row), REQUIRED_FIELDS)
            self.assertEqual(row["source"], "ChEMBL")
            self.assertTrue(row["molecule_url"].startswith(
                "https://www.ebi.ac.uk/chembl/explore/compound/"))
            self.assertTrue(row["scraped_at"].endswith("+00:00"))
        self.assertEqual(rows[0]["chembl_id"], "CHEMBL25")
        self.assertEqual(rows[0]["preferred_name"], "ASPIRIN")
        self.assertEqual(rows[0]["max_phase"], "4.0")
        self.assertEqual(rows[0]["first_approval"], 1950)
        self.assertEqual(rows[0]["molecular_formula"], "C9H8O4")
        self.assertEqual(rows[0]["molecular_weight"], 180.16)
        self.assertEqual(rows[0]["alogp"], 1.31)
        self.assertEqual(rows[0]["canonical_smiles"], "CC(=O)Oc1ccccc1C(=O)O")
        self.assertEqual(rows[0]["inchi_key"], "BSYNRYMUTXBXSQ-UHFFFAOYSA-N")
        self.assertIsNone(rows[1]["max_phase"])
        self.assertIsNone(rows[2]["first_approval"])

    def test_input_example(self):
        inp = json.loads(
            (SKILL_DIR / "examples" / "input-aspirin.json").read_text(encoding="utf-8")
        )
        self.assertEqual(inp, {"query": "aspirin", "maxResults": 3})

    def test_docs_install_and_links(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        for text in (readme, llms):
            self.assertIn("npx skills add benthepythondev00/chembl-molecules-scraper-skill", text)
            self.assertIn(ACTOR_URL, text)
            self.assertIn(MCP_URL, text)

    def test_no_prohibited_links_in_bundle(self):
        bad = ("github.io", "stripe.com", "gumroad.com", "rapidapi.com", "paypal.com",
               "api.market", "whop.com")
        for path in ROOT.rglob("*"):
            if not path.is_file() or "tests" in path.parts or path.suffix == ".pyc":
                continue
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
            for needle in bad:
                self.assertNotIn(needle, text, f"{needle} in {path.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
