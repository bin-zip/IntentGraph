import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from intentgraph import retrieval


def paper(pid, title, abstract=""):
    return {"paper_id": pid, "title": title, "abstract": abstract, "source": "synthetic"}


def query(text):
    return {"query_id": "test", "text": text}


class RetrievalTests(unittest.TestCase):
    def test_score_matches_hand_calculated_example(self):
        index = retrieval.BM25Retriever([paper("a", "cat cat"), paper("b", "dog dog")])
        results = index.retrieve(query("cat"))
        # N=2, df=1, avgdl=dl=2, tf=2 -> ln(2) * 4.4 / 3.2.
        self.assertEqual([r["paper"]["paper_id"] for r in results], ["a"])
        self.assertAlmostEqual(results[0]["retrieval_score"], math.log(2) * 4.4 / 3.2)

    def test_length_normalization_and_rare_terms(self):
        index = retrieval.BM25Retriever([paper("short", "cat"), paper("long", "cat dog dog dog"), paper("other", "dog")])
        self.assertEqual(index.retrieve(query("cat"))[0]["paper"]["paper_id"], "short")
        index = retrieval.BM25Retriever([paper("a", "common rare"), paper("b", "common other"), paper("c", "common third")])
        self.assertGreater(index.retrieve(query("rare"))[0]["retrieval_score"], index.retrieve(query("common"))[0]["retrieval_score"])

    def test_ties_are_stable_across_corpus_order_and_query_case(self):
        papers = [paper("b", "Graph learning"), paper("a", "Graph learning")]
        one = retrieval.BM25Retriever(papers).retrieve(query("GRAPH graph!"))
        two = retrieval.BM25Retriever(papers[::-1]).retrieve(query("graph"))
        self.assertEqual(one, two)
        self.assertEqual([r["paper"]["paper_id"] for r in one], ["a", "b"])
        self.assertEqual([r["initial_rank"] for r in one], [1, 2])

    def test_abstract_search_missing_text_and_no_match(self):
        index = retrieval.BM25Retriever([paper("a", "", "federated"), paper("b", "transformer"), paper("c", "")])
        self.assertEqual(index.retrieve(query("federated"))[0]["paper"]["paper_id"], "a")
        self.assertEqual(index.retrieve(query("unseen")), [])
        self.assertEqual(index.retrieve(query("!!!")), [])
        self.assertEqual(retrieval.BM25Retriever([]).retrieve(query("cat")), [])
        self.assertEqual(retrieval.BM25Retriever([paper("empty", "")]).retrieve(query("cat")), [])

    def test_invalid_inputs_and_duplicate_ids(self):
        index = retrieval.BM25Retriever([])
        for text in ("", "   ", None):
            with self.assertRaises(ValueError):
                index.retrieve(query(text))
        for limit in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                index.retrieve(query("cat"), limit)
        with self.assertRaises(ValueError):
            retrieval.BM25Retriever([paper("same", "cat"), paper("same", "dog")])
        bad = paper("a", "cat")
        bad["abstract"] = None
        with self.assertRaises(ValueError):
            retrieval.BM25Retriever([bad])
        bad = paper("a", "cat")
        bad["label"] = 2
        with self.assertRaises(ValueError):
            retrieval.BM25Retriever([bad])

    def test_limit_and_no_mutation_of_stored_papers(self):
        papers = [paper("a", "cat"), paper("b", "cat")]
        index = retrieval.BM25Retriever(papers)
        papers[0]["title"] = "changed outside"
        result = index.retrieve(query("cat"), 1)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["paper"]["title"], "cat")
        result[0]["paper"]["title"] = "changed return value"
        self.assertEqual(index.retrieve(query("cat"))[0]["paper"]["title"], "cat")

    def test_explicit_configuration_and_failure_clears_previous_index(self):
        retrieval._default_retriever = None
        with self.assertRaises(RuntimeError):
            retrieval.retrieve(query("cat"))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "papers.jsonl"
            path.write_text(json.dumps(paper("a", "cat")) + "\n", encoding="utf-8")
            retrieval.configure_retrieval(path)
            self.assertEqual(retrieval.retrieve(query("cat"))[0]["paper"]["paper_id"], "a")
            with self.assertRaises(FileNotFoundError):
                retrieval.configure_retrieval(Path(folder) / "missing.jsonl")
            with self.assertRaises(RuntimeError):
                retrieval.retrieve(query("cat"))


if __name__ == "__main__":
    unittest.main()
