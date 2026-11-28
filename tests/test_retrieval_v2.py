import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from intentgraph.retrieval import BM25Retriever, CONFIG, configure_retrieval, retrieve
from intentgraph.text_processing import EnglishAnalyzer


def paper(pid, title, abstract=""):
    return {"paper_id": pid, "title": title, "abstract": abstract, "source": "synthetic"}


def query(text):
    return {"query_id": "synthetic", "text": text}


class RetrievalV2Tests(unittest.TestCase):
    def test_plural_and_derivational_forms_match_without_changing_source(self):
        papers = [paper("a", "Embedding model", "Distilled knowledge"), paper("b", "Graphs")]
        index = BM25Retriever(papers, profile="bm25-v2")
        for text in ("embeddings", "distillation"):
            results = index.retrieve(query(text))
            self.assertEqual(results[0]["paper"], papers[0])
        self.assertEqual(BM25Retriever(papers).retrieve(query("embeddings")), [])

    def test_request_word_only_document_is_not_retrieved(self):
        index = BM25Retriever([paper("a", "Can you point me to a paper"), paper("b", "Transformer sentence embeddings")], profile="bm25-v2")
        plain = index.retrieve(query("transformer sentence embeddings"))
        polite = index.retrieve(query("Can you point me to a paper that discussed transformer sentence embeddings?"))
        self.assertEqual(plain, polite)
        self.assertEqual([x["paper"]["paper_id"] for x in polite], ["b"])

    def test_negation_numbers_and_technical_terms_are_retained(self):
        analyzer = EnglishAnalyzer()
        tokens = analyzer.query_tokens("not without no neural BERT T5 109")
        for token in ("not", "without", "no", "neural", "bert", "t5", "109"):
            self.assertIn(token, tokens)

    def test_empty_after_processing_and_zero_length_documents(self):
        index = BM25Retriever([paper("a", "the and"), paper("b", "")], profile="bm25-v2")
        self.assertEqual(index.retrieve(query("Could you recommend a paper?")), [])
        self.assertEqual(index.retrieve(query("unseen")), [])

    def test_default_and_explicit_v1_stay_equal_and_v2_has_own_config(self):
        papers = [paper("b", "cats"), paper("a", "cats")]
        default = BM25Retriever(papers)
        explicit = BM25Retriever(papers, profile="bm25-v1")
        updated = BM25Retriever(papers, profile="bm25-v2")
        self.assertEqual(default.retrieve(query("cats")), explicit.retrieve(query("cats")))
        self.assertEqual(default.config, CONFIG)
        self.assertEqual(default.config["version"], "bm25-v1")
        self.assertEqual(updated.config["version"], "bm25-v2")
        self.assertEqual([x["paper"]["paper_id"] for x in updated.retrieve(query("cat"))], ["a", "b"])
        with self.assertRaises(ValueError):
            BM25Retriever(papers, profile="unknown")

    def test_configured_public_entry_uses_selected_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "papers.jsonl"
            path.write_text(json.dumps(paper("a", "embedding")) + "\n")
            index = configure_retrieval(path, profile="bm25-v2")
            self.assertEqual(retrieve(query("embeddings"))[0]["paper"]["paper_id"], "a")
            self.assertEqual(index.config["stemmer_version"], "3.0.1")
