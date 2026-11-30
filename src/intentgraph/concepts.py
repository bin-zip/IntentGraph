"""Local paper–concept graph with verbatim evidence for every edge."""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import combinations
from math import log, sqrt

from .contracts import Candidate, Evidence, Paper

WORD = re.compile(r"[^\W_]+(?:[-'][^\W_]+)*")
BREAK = re.compile(r"[^\w\s-]")
MAX_CUE_WORDS = 6
STOP = set("""
a an all also and are as at be been by can compared could demonstrates does for from
has have how in into is it its may more most new notably of on one or our out over
paper present propose proposed research results show study than that the their
them these this those to under use used using via was we were what when where
which while who will with within without work would you approach method model
framework algorithm task dataset performance learning based network neural
""".split())

# A small vocabulary of high-precision role cues. Evidence and option availability
# still come entirely from the current papers. Local phrases can add new entries.
ROLE_PHRASES = {
    "method": (
        "quantization", "pruning", "knowledge distillation", "tensor decomposition",
        "sparse optimization", "low rank approximation", "weight sharing",
        "differential privacy", "secure aggregation", "robust aggregation",
        "graph retrieval", "graph rag", "dense retrieval", "sparse retrieval",
        "query rewriting", "query expansion", "iterative retrieval",
        "parametric retrieval", "collaborative retrieval", "neurosymbolic retrieval",
        "contrastive learning", "reinforcement learning", "supervised learning",
        "prompt tuning", "fine tuning", "in context learning", "self training",
    ),
    "partition": ("vertical federated learning", "horizontal federated learning"),
    "goal": (
        "memory footprint", "inference latency", "energy efficiency",
        "communication efficiency", "privacy preservation", "robustness",
        "fairness", "factual accuracy", "hallucination", "interpretability",
        "domain adaptation", "data heterogeneity", "reasoning", "privacy protection",
    ),
    "task": (
        "question answering", "text summarization", "information extraction", "code generation",
    ),
    "application": (
        "medical imaging", "healthcare", "edge devices", "mobile devices",
        "scientific literature", "software engineering", "chemistry", "finance",
        "robotics", "natural language processing", "conversational systems", "engineering design",
    ),
}
# b-v2 adds common computer-science directions so free-form searches over the
# full corpus or Acemap find recognisable options more often. b-v1 keeps the
# exact vocabulary behind the documented development results.
EXTRA_ROLE_PHRASES = {
    "method": (
        "graph neural network", "diffusion model", "data augmentation",
        "adversarial training", "active learning", "meta learning", "transfer learning",
        "few shot learning", "zero shot learning", "chain of thought", "instruction tuning",
        "low rank adaptation", "adapter", "mixture of experts", "retrieval augmented generation",
        "curriculum learning", "multi task learning", "self supervised learning",
        "semi supervised learning", "unsupervised learning", "preference optimization",
        "reinforcement learning from human feedback", "prompt engineering", "synthetic data",
        "knowledge graph", "continual learning", "federated learning", "attention mechanism",
        "variational autoencoder", "generative adversarial network",
        "pre training", "pretraining", "data selection", "beam search", "decoding strategy",
        "sparse attention", "early exit", "speculative decoding", "model merging", "ensemble",
        "graph convolution", "contrastive decoding", "self consistency", "multi agent",
        "tool learning", "self reflection", "human feedback", "weak supervision",
        "distant supervision", "back translation", "masked language modeling", "word embedding",
        "convolutional neural network", "recurrent neural network", "lstm", "bayesian inference",
        "gradient descent", "evolutionary algorithm", "monte carlo tree search", "imitation learning",
        "offline reinforcement learning", "policy gradient", "q learning", "neural architecture search",
    ),
    "goal": (
        "efficiency", "calibration", "explainability", "safety", "toxicity", "social bias",
        "generalization", "faithfulness", "scalability", "uncertainty estimation", "data efficiency",
        "memory efficiency", "long context", "alignment", "jailbreak", "factuality",
        "out of distribution", "compositional generalization", "sample efficiency", "convergence",
        "trustworthiness", "controllability", "diversity", "consistency", "accessibility",
    ),
    "task": (
        "machine translation", "named entity recognition", "sentiment analysis",
        "text classification", "relation extraction", "dialogue generation", "speech recognition",
        "image captioning", "visual question answering", "semantic parsing", "fact checking",
        "commonsense reasoning", "mathematical reasoning", "text generation", "document retrieval",
        "event extraction", "entity linking", "natural language inference", "reading comprehension",
        "summarization", "speech translation", "text to sql", "keyphrase extraction",
        "stance detection", "hate speech detection", "misinformation detection", "paraphrase generation",
        "grammatical error correction", "dependency parsing", "coreference resolution",
        "image classification", "object detection", "semantic segmentation", "link prediction",
        "node classification", "recommendation", "anomaly detection", "time series forecasting",
        "text to image generation", "story generation", "data to text generation",
    ),
    "application": (
        "biomedical", "clinical", "legal", "education", "social media", "e commerce",
        "mental health", "news articles", "autonomous driving", "low resource languages",
        "scientific discovery", "customer service", "cybersecurity", "climate", "law",
        "medicine", "drug discovery", "electronic health records", "smart contracts",
        "internet of things", "recommender systems", "search engines", "programming",
    ),
}
# Cue phrases that stop right before one of these nouns are truncated
# ("using large language [models]") or name no research direction.
TRUNCATING_HEADS = {
    "model", "network", "framework", "approach", "method", "algorithm", "learning",
    "task", "dataset", "system", "technique", "architecture", "pipeline",
}
GENERIC_HEADS = {
    "perspective", "information", "state", "paradigm", "view", "lens", "way", "manner",
    "strategy", "mechanism", "signal", "modification", "excluding", "insight", "cue", "aspect",
    "factor", "level", "setting", "principle", "process", "scheme", "module", "unit",
}
# Background fields of the whole computer-science corpus, not a direction.
V2_EXCLUDED = {"natural language processing"}
PROFILES = ("b-v1", "b-v2", "b-v3", "b-v4", "b-v4-wide")
DEFAULT_PROFILE = "b-v4"


def role_vocabulary(profile: str) -> dict[str, tuple[str, ...]]:
    if profile not in PROFILES:
        raise ValueError(f"unknown B profile: {profile}")
    if profile == "b-v1":
        return ROLE_PHRASES
    return {role: tuple(p for p in ROLE_PHRASES.get(role, ()) + EXTRA_ROLE_PHRASES.get(role, ())
                        if p not in V2_EXCLUDED)
            for role in ROLE_PHRASES.keys() | EXTRA_ROLE_PHRASES.keys()}


ROLE_CUE = re.compile(
    r"\b(?P<cue>using|via|based on|in the context of)\s+"
    r"(?:(?:a|an|the)\s+)?(?P<phrase>[\w-]+(?:\s+[\w-]+)*)",
    re.IGNORECASE,
)
ACRONYM = re.compile(r"\b([^.;:,()\n]{3,110})\s*\(([A-Z][A-Z0-9]{1,9})\)")


def normalize_word(word: str) -> str:
    word = word.casefold()
    word = {"quantisation": "quantization", "quantised": "quantized"}.get(word, word)
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("s") and len(word) > 3 and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def tokens(text: str) -> tuple[str, ...]:
    return tuple(
        normalize_word(part)
        for match in WORD.finditer(text)
        for part in match.group().split("-")
    )


def vector(text: str) -> Counter[str]:
    words = tokens(text)
    return Counter(word for word in words if word not in STOP and any(c.isalpha() for c in word))


def cosine(left: dict[str, float], right: dict[str, float]) -> float:
    if not left or not right:
        return 0.0
    numerator = sum(value * right.get(key, 0.0) for key, value in left.items())
    return numerator / sqrt(sum(x*x for x in left.values()) * sum(x*x for x in right.values()))


def text_vectors(candidates: list[Candidate]) -> tuple[list[dict[str, float]], dict[str, float]]:
    counts = [vector(row["paper"]["title"]) for row in candidates]
    for count, row in zip(counts, candidates):
        count.update(vector(row["paper"]["title"]))
        count.update(vector(row["paper"]["abstract"]))
    df = Counter(word for count in counts for word in count)
    idf = {word: 1 + log((len(counts) + 1) / (frequency + 1)) for word, frequency in df.items()}
    return [weighted(count, idf) for count in counts], idf


def weighted(count: Counter[str], idf: dict[str, float]) -> dict[str, float]:
    return {word: (1 + log(n)) * idf.get(word, 1.0) for word, n in count.items()}


def acronym_aliases(papers: list[Paper]) -> dict[tuple[str, ...], tuple[str, ...]]:
    definitions = defaultdict(set)
    for paper in papers:
        for text in (paper["title"], paper["abstract"]):
            for match in ACRONYM.finditer(text):
                long, short = match.groups()
                words = WORD.findall(long)[-len(short):]
                if len(words) == len(short) and "".join(w[0] for w in words).upper() == short:
                    definitions[tokens(short)].add(tokens(" ".join(words)))
    return {short: next(iter(terms)) for short, terms in definitions.items() if len(terms) == 1}


@dataclass
class Mention:
    label: str
    evidence: Evidence
    weight: float


@dataclass
class Concept:
    key: tuple[str, ...]
    mentions: dict[int, Mention] = field(default_factory=dict)
    roles: Counter[str] = field(default_factory=Counter)
    aliases: set[tuple[str, ...]] = field(default_factory=set)
    typed: bool = False

    @property
    def label(self) -> str:
        full_forms = [
            mention for mention in self.mentions.values()
            if len(tokens(mention.label)) == len(self.key)
        ]
        return max(full_forms or list(self.mentions.values()), key=lambda m: m.weight).label


def quote_for(text: str, start: int, end: int) -> str:
    """Return a short original context window, at word boundaries."""
    if len(text) <= 200:
        return text.strip()
    base = max(0, start-70)
    first_space = re.search(r"\s", text[base:start])
    offset = base + first_space.end() if base and first_space else base
    right = text[end:min(len(text), end+90)]
    cut = max(right.rfind(" "), right.rfind("\n"))
    return text[offset:end+(cut if cut >= 0 else len(right))].strip()


def role_cues(text: str, strict: bool = False) -> dict[tuple[str, ...], str]:
    cues = {}
    for match in ROLE_CUE.finditer(text):
        cue = match["cue"].casefold()
        words = tokens(match["phrase"])
        term = []
        stop_word = None
        for word in words:
            if word in STOP or word in {"that", "via", "achieve", "improve", "address", "enable"}:
                stop_word = word
                break
            term.append(word)
        if strict and term and (stop_word in TRUNCATING_HEADS or term[-1] in GENERIC_HEADS):
            continue
        if 2 <= len(term) <= MAX_CUE_WORDS and term[-1] not in {"federated", "deep", "large", "augmented"}:
            cues[tuple(term)] = "application" if cue == "in the context of" else "method"
    return cues


def extract_concepts(
    candidates: list[Candidate], profile: str = "b-v1",
) -> tuple[list[Concept], list[dict[str, float]]]:
    papers = [row["paper"] for row in candidates]
    aliases = acronym_aliases(papers)
    strict = profile != "b-v1"
    typed = {tokens(p): role for role, phrases in role_vocabulary(profile).items() for p in phrases}
    concepts: dict[tuple[str, ...], Concept] = {}
    max_words = max(3, *(len(term) for term in typed))
    for index, paper in enumerate(papers):
        for name in ("title", "abstract"):
            text = paper[name]
            cues = role_cues(text, strict) if name == "title" else {}
            matches = list(WORD.finditer(text))
            width = max(max_words, max(map(len, cues), default=0))
            for i, first in enumerate(matches):
                for j in range(i, min(i + width, len(matches))):
                    last = matches[j]
                    if j > i and BREAK.search(text[matches[j-1].end():last.start()]):
                        break
                    phrase = text[first.start():last.end()]
                    surface = tokens(phrase)
                    key = aliases.get(surface, surface)
                    if len(key) > max_words and surface not in aliases and key not in cues:
                        continue
                    role = typed.get(key)
                    if role is None and key in cues:
                        proposed = cues[key]
                        known = [typed[key[:n]] for n in range(1, len(key)) if key[:n] in typed]
                        if not known or known[-1] == proposed:
                            role = proposed
                    if not role and (
                        any(word in STOP for word in surface)
                        or any(not word.isalpha() or len(word) <= 1 for word in surface)
                    ):
                        continue
                    concept = concepts.setdefault(key, Concept(key))
                    concept.aliases.add(surface)
                    concept.typed = concept.typed or key in typed
                    weight = 1.0 if name == "title" else 0.36 / (1 + first.start() / 1500)
                    previous = concept.mentions.get(index)
                    label = " ".join(phrase.split())
                    if previous is None or weight > previous.weight:
                        concept.mentions[index] = Mention(label, {
                            "paper_id": paper["paper_id"],
                            "field": name,
                            "quote": quote_for(text, first.start(), last.end()),
                        }, weight)
                    if role:
                        concept.roles[role] += 3 if key in typed else 1
    # Project the bipartite graph to one sparse concept vector per candidate.
    # Single-paper and ubiquitous phrases do not connect papers usefully.
    edges: list[dict[str, float]] = [{} for _ in papers]
    for key, concept in concepts.items():
        df = len(concept.mentions)
        if 2 <= df < len(papers):
            idf = log(len(papers) / df)
            for index, mention in concept.mentions.items():
                edges[index][" ".join(key)] = idf * mention.weight * (1 + 0.15 * (len(key)-1))
    return list(concepts.values()), edges


def contains(haystack: tuple[str, ...], needle: tuple[str, ...]) -> bool:
    return any(haystack[i:i+len(needle)] == needle for i in range(len(haystack)-len(needle)+1))


def neighbor_matrix(text: list[dict[str, float]], graph: list[dict[str, float]], *,
                    use_graph: bool, dense: list[list[float]] | None = None) -> list[list[float]]:
    size = len(text)
    weights = [[0.0] * size for _ in text]
    for i, j in combinations(range(size), 2):
        semantic = cosine(text[i], text[j])
        if dense is not None:
            semantic = 0.35 * semantic + 0.65 * max(0.0, sum(a*b for a, b in zip(dense[i], dense[j])))
        value = semantic if not use_graph else 0.60 * semantic + 0.40 * cosine(graph[i], graph[j])
        weights[i][j] = weights[j][i] = value
    return weights
