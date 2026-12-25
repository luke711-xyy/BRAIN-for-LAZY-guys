"""Synthetic diagnostic of separate retrieval and temporal lookup.

Does not assert a particular QMD ranking or evaluate an LLM's action.
"""
import pathlib, sys, tempfile, unittest
from unittest.mock import patch
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import hybrid_search as hybrid
import knowledge
import memory_layer

class TemporalRetrievalTests(unittest.TestCase):
    def test_topk_is_not_current_truth(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            vault = root / "vault"
            vault.mkdir()
            def source(title, summary, suffix):
                result = knowledge.add(vault, dict(title=title, summary=summary,
                    url=f"https://example.org/{suffix}", status="verified", kind="reference"))
                return knowledge.metadata((vault / result["path"]).read_text())["kg_id"]
            a = source("Widget setting", "Widget setting: Alpha", "a")
            b = source("Updated operating choice", "Widget setting now Beta", "b")
            c = source("Widget setting separate project", "Widget setting: Gamma", "c")
            source("Widget setting late snapshot", "Widget setting: older Alpha snapshot", "old")
            d = source("Widget setting unresolved alternative", "Widget setting: Delta", "d")
            ledger = memory_layer.MemoryLedger(root / "ledger.sqlite")
            try:
                ledger.sync(vault)
                with patch.object(memory_layer,"now", return_value="2027-01-01T00:00:00+00:00"):
                    ledger.add_claim("A","Widget","setting","Alpha",a,"2027-01-01","project1")
                with patch.object(memory_layer,"now", return_value="2027-01-15T00:00:00+00:00"):
                    ledger.add_claim("B","Widget","setting","Beta",b,"2027-01-10","project1",supersedes="A")
                    ledger.add_claim("C","Widget","setting","Gamma",c,"2027-01-10","project2")
                with patch.object(hybrid,"STATE",root/"isolated-qmd"):
                    retrieved = hybrid.search(vault,ledger,"Widget setting",1,as_of="2027-01-25")
                self.assertEqual(retrieved["mode"],"fts-fallback")
                self.assertEqual(retrieved["results"][0]["id"],a)
                # Use the ledger, not the top-ranked excerpt. An actual caller
                # should also read back each selected claim's verified source.
                def mock_decision(when, known_at=None):
                    active = [r for r in ledger.claims_as_of(when,known_at)
                              if (r["subject"],r["predicate"],r["scope"]) == ("Widget","setting","project1")
                              and ledger.get(r["source_id"])["status"] == "verified"
                              and ledger.get(r["source_id"])["available"]]
                    values = {r["value"] for r in active}
                    return (values.pop(), active[0]["source_id"]) if len(values)==1 else None
                self.assertEqual(mock_decision("2027-01-25"),("Beta",b))
                self.assertEqual(mock_decision("2027-01-05"),("Alpha",a))
                self.assertEqual(mock_decision("2027-01-12","2027-01-12T00:00:00+00:00"),("Alpha",a))
                with patch.object(memory_layer,"now",return_value="2027-01-24T00:00:00+00:00"):
                    ledger.add_claim("D","Widget","setting","Delta",d,"2027-01-20","project1")
                self.assertIsNone(mock_decision("2027-01-25"))
            finally:
                ledger.close()
