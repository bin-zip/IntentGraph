"""Versioned English preprocessing; never reads queries, labels or corpus files."""

from functools import lru_cache
from importlib.metadata import version
import re
from threading import Lock

# Conservative function-word list. Keep no/not/nor/without and technical words.
STOPWORDS = frozenset("""
a an the and or but if then than as at by for from in into of on onto to with
about above after again all also am are be been being below between both can
could did do does doing during each few had has have having he her here hers
herself him himself his how i it its itself me more most my myself once only
other our ours ourselves out over own same she should so some such that their
theirs them themselves there these they this those through too under until up
very was we were what when where which while who whom why will would you your
yours yourself yourselves
""".split())

# Query-only request words; not a list derived from reference paper IDs.
QUERY_BOILERPLATE = frozenset("""
paper papers literature research study studies publication publications
recommend recommends recommended suggest suggests suggested point direct
refer provide list find looking discuss discussed discusses explore explores
""".split())


class EnglishAnalyzer:
    def __init__(self):
        from snowballstemmer import EnglishStemmer

        stemmer = EnglishStemmer()  # Explicit pure-Python backend, independent of optional PyStemmer.
        lock = Lock()

        @lru_cache(maxsize=100_000)
        def stem(word):
            # Snowball instances are mutable; cache misses must not race in a shared index.
            with lock:
                return stemmer.stemWord(word)

        self._stem = stem
        self.metadata = {
            "stopwords": sorted(STOPWORDS), "query_boilerplate": sorted(QUERY_BOILERPLATE),
            "stemming": "Snowball English (Porter2)",
            "stemmer_package": "snowballstemmer", "stemmer_version": version("snowballstemmer"),
            "stemmer_backend": "EnglishStemmer (pure Python)",
        }

    def tokens(self, text):
        return [self._stem(word) for word in re.findall(r"[a-z0-9]+", text.lower()) if word not in STOPWORDS]

    def query_tokens(self, text):
        return [self._stem(word) for word in re.findall(r"[a-z0-9]+", text.lower())
                if word not in STOPWORDS and word not in QUERY_BOILERPLATE]
