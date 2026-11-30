"""Evidence-backed facets and one-turn clarification policies."""

from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from math import isfinite, log, log2, sqrt
import re
from typing import Mapping, Sequence

from .concepts import DEFAULT_PROFILE, PROFILES, Concept, contains, cosine, extract_concepts, neighbor_matrix
from .concepts import text_vectors, tokens, vector, weighted
from .contracts import Candidate, Decision, Option, Query
from .reranking import rerank
from .text_processing import QUERY_BOILERPLATE, STOPWORDS

QUESTIONS = {
    "method": "Which approach would you like to focus on?",
    "partition": "How is the data distributed across the participants?",
    "goal": "Which research goal matters most for your search?",
    "task": "Which task are you trying to solve?",
    "application": "Which application would you like to focus on?",
    "direction": "Which research direction is closest to what you are looking for?",
}
POLICIES = {"selective", "always_ask", "semantic_only", "semantic_always_ask"}
MAX_EVIDENCE_PAPERS = 3
MIN_RELATIVE_TOPIC_SIMILARITY = 0.5
# b-v3 and b-v4: expected value of the answer (EVPI-style one-step lookahead).
EVPI_SHORTLIST = 14
EVPI_MIN_GAIN = 0.005
EVPI_MIN_QUALITY = 0.08
EVPI_MIXED = True
# B's answer model: a direction named in the target's title is recognised for sure,
# one found only in its abstract half the time.
EVPI_ABSTRACT_ANSWER = 0.5


@dataclass(frozen=True)
class EvpiSettings:
    max_options: int        # options per question (2 up to this many)
    prior: str              # target prior: "topical" papers only, or "uniform" over the pool
    min_plain_support: int  # on-topic papers an untyped phrase needs to become a direction


# b-v4 differs only in these settings; they were chosen on the dev split of the
# full corpus and checked once on its test split and on a second corpus.
# b-v4-wide asks with up to four options. The demo's Decision contract allows
# two or three, so it is an evaluation profile only.
EVPI = {
    "b-v3": EvpiSettings(max_options=3, prior="topical", min_plain_support=3),
    "b-v4": EvpiSettings(max_options=3, prior="uniform", min_plain_support=2),
    "b-v4-wide": EvpiSettings(max_options=4, prior="uniform", min_plain_support=2),
}


GENERIC_MODIFIERS = set("""
real world trade off high low quality fine grained large small scale long short term wide range end
open source human like level based aware driven oriented free better good strong simple general
specific multi single first second further future recent current key main
""".split())
EDGE_WORDS = {"multiple", "among", "across", "several", "within", "various", "many", "different", "tuned", "trained"}
# Words of paper boilerplate ("equal contribution", "simple yet", "manually annotated").
BOILERPLATE = {"contribution", "equal", "yet", "manually", "annotated", "purpose", "detect", "compressed",
               "propose", "proposed", "paper", "work", "study", "show", "shows", "achieve", "achieves"}


def is_maximal(concept: Concept, texts: list[tuple[str, ...]]) -> bool:
    """False when the phrase is mostly a prefix of one longer term ("word error" → rate)."""
    key, size = concept.key, len(concept.key)
    following = Counter()
    total = 0
    for index in concept.mentions:
        words = texts[index]
        for i in range(len(words) - size + 1):
            if words[i:i + size] == key:
                total += 1
                if i + size < len(words):
                    following[words[i + size]] += 1
    return not total or not following or following.most_common(1)[0][1] / total < 0.5


def plain_direction(concept, query_terms, query_content, topical, size, texts, settings=EVPI["b-v3"]) -> bool:
    """An untyped shared phrase that may still name a direction (b-v3 and later)."""
    from .insight import FILLER

    edges = {concept.key[0], concept.key[-1]}
    if set(concept.key) <= GENERIC_MODIFIERS or edges & (STOPWORDS | EDGE_WORDS) or set(concept.key) & BOILERPLATE \
            or not is_maximal(concept, texts):
        return False
    support = topical.intersection(concept.mentions)
    # Single words ("Context", "Prompt") are too vague to name a direction.
    if len(concept.key) < 2 or len(support) < settings.min_plain_support or len(concept.mentions) > 0.8 * size:
        return False
    if set(concept.key) & FILLER or contains(query_terms, concept.key) or set(concept.key) <= set(query_terms):
        return False
    if query_content and query_content <= set(concept.key):
        return False
    return all(word.isalpha() for word in concept.key) and any(len(word) > 3 for word in concept.key)


@dataclass
class Facet:
    concept: Concept
    direct: list[float]
    affinity: list[float]
    quality: float
    ranking: list[int]


@dataclass
class Clarification:
    """Proposal before policy gating; useful for matched ablations and evaluation."""

    question: str
    options: list[Option]
    scores: dict[str, float]
    reason: str


def validate_candidates(candidates: list[Candidate]) -> None:
    paper_ids = set()
    for rank, row in enumerate(candidates, 1):
        paper_id = row["paper"]["paper_id"]
        if not paper_id or paper_id in paper_ids:
            raise ValueError("candidate IDs must be non-empty and unique")
        if row["initial_rank"] != rank or not isfinite(row["retrieval_score"]):
            raise ValueError("candidate ranks must be consecutive and retrieval scores finite")
        paper_ids.add(paper_id)


def normalized_embeddings(
    candidates: list[Candidate], embeddings: Mapping[str, Sequence[float]] | None,
) -> list[list[float]] | None:
    if embeddings is None:
        return None
    rows = [embeddings[row["paper"]["paper_id"]] for row in candidates]
    dimension = len(rows[0])
    result = []
    for row in rows:
        norm = sqrt(sum(value * value for value in row))
        if dimension != len(row) or not norm or not isfinite(norm):
            raise ValueError("embedding rows must have equal dimensions and finite nonzero norms")
        result.append([value / norm for value in row])
    return result


def top_distance(left: list[int], right: list[int]) -> float:
    """Normalized distance between discounted exposures in two top tens."""
    discount = [1 / log2(rank + 2) for rank in range(min(10, len(left)))]
    a = dict(zip(left, discount))
    b = dict(zip(right, discount))
    return sum(abs(a.get(i, 0) - b.get(i, 0)) for i in a.keys() | b.keys()) / (2 * sum(discount))


def distinct(left: Facet, right: Facet) -> bool:
    a, b = left.concept.key, right.concept.key
    if contains(a, b) or contains(b, a):
        return False
    shared = sum(min(x, y) for x, y in zip(left.direct, right.direct))
    union = sum(max(x, y) for x, y in zip(left.direct, right.direct))
    return shared / union <= 0.6 and top_distance(left.ranking, right.ranking) >= 0.10


def representative_indices(
    facets: tuple[Facet, ...], scope: set[int] | None,
) -> list[list[int]] | None:
    preferences = []
    for facet in facets:
        alternatives = [other for other in facets if other is not facet]
        eligible = [
            index for index in facet.concept.mentions
            if (scope is None or (index in scope and facet.direct[index] == 1.0))
            and facet.direct[index] > max(other.direct[index] for other in alternatives) + 1e-9
        ]
        if not eligible:
            return None
        eligible.sort(key=lambda i: (-facet.direct[i], -facet.affinity[i], i))
        preferences.append(eligible[:MAX_EVIDENCE_PAPERS])
    return preferences


def make_facet(
    concept: Concept, neighbors: list[list[float]], relevance: list[float],
    document_weights: list[float], topical_papers: set[int],
) -> Facet:
    direct = [0.0] * len(relevance)
    for index, mention in concept.mentions.items():
        if index in topical_papers:
            direct[index] = mention.weight
    # One-hop propagation gives papers with related text or neighboring
    # concepts some affinity without making them evidence for the facet.
    affinity = []
    for i, row in enumerate(neighbors):
        linked = max((row[j] * direct[j] for j in concept.mentions), default=0.0)
        affinity.append(direct[i] + 0.45 * linked)
    ranking = sorted(range(len(direct)), key=lambda i: (-affinity[i] - 0.30 * relevance[i], i))
    coverage = min(1.0, sum(w * signal for w, signal in zip(document_weights, direct)) / 0.20)
    title_support = min(1.0, sum(value == 1.0 for value in direct) / 2)
    quality = 0.65 * coverage + 0.35 * title_support
    return Facet(concept, direct, affinity, quality, ranking)


def score_question(facets: tuple[Facet, ...], document_weights: list[float]) -> dict[str, float]:
    weights = [sum(w * score for w, score in zip(document_weights, facet.affinity)) for facet in facets]
    probabilities = [value / sum(weights) for value in weights]
    uncertainty = -sum(p * log(p) for p in probabilities) / log(len(facets))
    initial = list(range(len(document_weights)))
    movement = sum(p * top_distance(initial, facet.ranking) for p, facet in zip(probabilities, facets))
    pairs = list(combinations(facets, 2))
    separation = sum(top_distance(a.ranking, b.ranking) for a, b in pairs) / len(pairs)
    support = min(facet.quality for facet in facets)
    ask_score = uncertainty * support * sqrt(movement * separation)
    return {
        "ask_score": ask_score, "uncertainty": uncertainty, "support": support,
        "estimated_top10_movement": movement, "estimated_top10_separation": separation,
    }


def expected_gain(
    query: Query, candidates: list[Candidate], facets: tuple[Facet, ...], options: list[Option],
    prior: list[float], cache: dict,
) -> tuple[float, float, float]:
    """Expected reciprocal-rank gain of asking, the expected answer rate, and the
    expected reciprocal rank of the target without asking.

    One-step lookahead: for every candidate as a possible target, B predicts
    the answer from its own evidence (the option whose phrase that paper
    mentions most strongly; none means the user keeps the overview), asks C
    how the chosen option would rerank the pool, and weighs the change in the
    target's reciprocal rank by the prior over targets.
    """
    positions = []
    for facet, option in zip(facets, options):
        key = option["intent_text"]
        if key not in cache:
            cache[key] = {row["paper_id"]: rank for rank, row in enumerate(rerank(query, candidates, option), 1)}
        positions.append(cache[key])
    gain = answered = 0.0
    before = sum(p / row["initial_rank"] for p, row in zip(prior, candidates))
    for index, row in enumerate(candidates):
        weights = [facet.concept.mentions[index].weight if index in facet.concept.mentions else 0.0
                   for facet in facets]
        best = max(range(len(facets)), key=lambda k: weights[k])
        if weights[best] <= 0:
            continue
        rank = positions[best][row["paper"]["paper_id"]]
        # A phrase in the title is answered for sure; one only in the abstract less so.
        sure = 1.0 if weights[best] == 1.0 else EVPI_ABSTRACT_ANSWER
        gain += prior[index] * sure * (1 / rank - 1 / row["initial_rank"])
        answered += prior[index] * sure
    return gain, answered, before


def analyze(
    query: Query, candidates: list[Candidate], *, use_graph: bool = True,
    embeddings: Mapping[str, Sequence[float]] | None = None, profile: str = DEFAULT_PROFILE,
) -> Clarification:
    if profile not in PROFILES:
        raise ValueError(f"unknown B profile: {profile}")
    validate_candidates(candidates)
    if not query["text"].strip():
        raise ValueError("query text must be non-empty")
    if len(candidates) < 2:
        return Clarification("", [], {}, "Fewer than two candidate papers.")

    if set(tokens(query["text"])) & {"overview", "survey", "landscape", "overviewing"}:
        return Clarification("", [], {}, "The query explicitly requests an overview.")

    text, idf = text_vectors(candidates)
    query_vector = {
        term: value for term, value in weighted(vector(query["text"]), idf).items()
        if term in idf and term not in QUERY_BOILERPLATE and term not in STOPWORDS
    }
    relevance = [cosine(query_vector, row) for row in text]
    floor = max(relevance) * MIN_RELATIVE_TOPIC_SIMILARITY
    topical_papers = {i for i, score in enumerate(relevance) if score > 0 and score >= floor}
    if len(topical_papers) < 2:
        return Clarification("", [], {}, "Fewer than two candidates support the query topic.")

    concepts, graph = extract_concepts(candidates, profile)
    ranks = range(len(candidates))
    raw_weights = [(0.4 + relevance[i]) / log2(i + 2) for i in ranks]
    document_weights = [w / sum(raw_weights) for w in raw_weights]
    neighbors = neighbor_matrix(
        text, graph, use_graph=use_graph, dense=normalized_embeddings(candidates, embeddings),
    )
    query_terms = tokens(query["text"])
    query_content = set(query_vector)

    by_role: dict[str, list[Facet]] = {role: [] for role in QUESTIONS if role != "direction"}
    specified_roles = set()
    scopes = []
    mixed: list[Facet] = []
    paper_tokens = [tokens(row["paper"]["title"] + " . " + row["paper"]["abstract"]) for row in candidates]
    for concept in concepts:
        if not concept.roles:
            if profile in EVPI and EVPI_MIXED and plain_direction(
                    concept, query_terms, query_content, topical_papers, len(candidates), paper_tokens, EVPI[profile]):
                facet = make_facet(concept, neighbors, relevance, document_weights, topical_papers)
                if facet.quality >= EVPI_MIN_QUALITY:
                    mixed.append(facet)
            continue
        role = concept.roles.most_common(1)[0][0]
        support = topical_papers.intersection(concept.mentions)
        in_title = any(concept.mentions[i].weight == 1.0 for i in support)
        if len(support) < 2 and not in_title:
            continue
        # b-v2: a phrase found only through a title cue ("... via X") must
        # recur in at least two on-topic papers to count as a direction.
        if profile != "b-v1" and not concept.typed and len(support) < 2:
            continue
        matches = [alias for alias in concept.aliases | {concept.key} if contains(query_terms, alias)]
        if matches:
            if any(set(vector(" ".join(alias))) < query_content for alias in matches):
                specified_roles.add(role)
                scopes.append(support)
            continue
        if set(concept.key) <= set(query_terms) or query_content <= set(concept.key):
            continue
        facet = make_facet(concept, neighbors, relevance, document_weights, topical_papers)
        if facet.quality >= (EVPI_MIN_QUALITY if profile in EVPI else 0.18):
            by_role[role].append(facet)
            mixed.append(facet)

    best = Clarification("", [], {}, "No two contrastive directions with sufficient paper evidence.")
    best_value = 0.0
    # A new distinction in a constrained query needs representative papers
    # within that scope. Mentions outside it cannot justify another question.
    scope = set.intersection(*scopes) if scopes else None
    evpi = EVPI.get(profile)
    if evpi:
        if evpi.prior == "topical":
            prior = [(i in topical_papers) / len(topical_papers) for i in ranks]
        else:
            prior = [1 / len(candidates)] * len(candidates)
        cache: dict = {}
    groups = list(by_role.items())
    if evpi and EVPI_MIXED:
        groups.append(("direction", [f for f in mixed if not (f.concept.roles and f.concept.roles.most_common(1)[0][0] in specified_roles)]))
    for role, facets in groups:
        if role in specified_roles:
            continue
        shortlist = sorted(facets, key=lambda f: (-f.quality, f.concept.key))[:EVPI_SHORTLIST if evpi else 8]
        for count in range(2, (evpi.max_options if evpi else 3) + 1):
            for options in combinations(shortlist, count):
                if not all(distinct(a, b) for a, b in combinations(options, 2)):
                    continue
                if evpi and len({"".join(f.concept.key) for f in options}) < count:
                    continue  # spelling variants: "pre training" / "pretraining"
                reps = representative_indices(options, scope)
                if reps is None:
                    continue
                scores = score_question(options, document_weights)
                if evpi:
                    rendered = render_options(query, options, reps, profile)
                    gain, answered, before = expected_gain(query, candidates, options, rendered, prior, cache)
                    scores.update(expected_gain=gain, expected_answer_rate=answered, expected_rr_before=before)
                    value = gain - 0.001 * (count - 2)
                else:
                    # On close scores, prefer two choices and the more strongly
                    # supported question over one with an extra marginal option.
                    value = scores["ask_score"] - 0.015 * (count - 2)
                if value <= best_value:
                    continue
                best_value = value
                best = Clarification(
                    QUESTIONS[role], rendered if evpi else render_options(query, options, reps, profile), scores,
                    f"Found {count} literature-supported directions for {role}.",
                )
    if not best.options and specified_roles:
        best.reason = "The query specifies a focus and the pool supports no other clear distinction."
    return best


def display_case(label: str) -> str:
    """Soften labels copied from all-caps titles; short words stay as acronyms."""
    if not label.isupper() or len(label) <= 5:
        return label
    small = {"a", "an", "and", "as", "at", "by", "for", "in", "of", "on", "or", "the", "to", "via"}
    return re.sub(r"[^\W\d_]+", lambda m: m.group() if len(m.group()) <= 3 and m.group().casefold() not in small
                  else m.group().capitalize(), label)


def render_options(
    query: Query, facets: tuple[Facet, ...], reps: list[list[int]], profile: str = "b-v1",
) -> list[Option]:
    result = []
    for number, (facet, indices) in enumerate(zip(facets, reps), 1):
        label = facet.concept.label
        label = re.sub(r"\s+", " ", label).strip()
        if profile != "b-v1":
            label = display_case(label)
        evidence = [facet.concept.mentions[i].evidence for i in indices]
        intent = f"{query['text'].strip()} — focus on {label}"
        if profile in EVPI:
            # The chosen direction weighs twice the query words in C's intent vector.
            intent += f", {label}"
        result.append({
            "option_id": f"direction-{number}", "label": label[0].upper() + label[1:],
            "intent_text": intent, "evidence": evidence,
        })
    return result


def apply_policy(proposal: Clarification, policy: str, threshold: float) -> Decision:
    if policy not in POLICIES:
        raise ValueError(f"unknown clarification policy: {policy}")
    if not isfinite(threshold) or not 0.0 <= threshold <= 1.0:
        raise ValueError("threshold must be within [0, 1]")
    ungated = policy in {"always_ask", "semantic_always_ask"}
    gain = proposal.scores.get("expected_gain")
    passes = (gain if gain is not None else proposal.scores.get("ask_score", 0)) >= threshold
    ask = bool(proposal.options) and (ungated or passes)
    reason = proposal.reason
    if proposal.options:
        reason += " An eligible question is always asked by this policy." if ungated else (
            f" Expected reciprocal-rank gain {gain:.4f}, minimum {threshold:.4f}." if gain is not None
            else f" Ask score {proposal.scores['ask_score']:.3f}, threshold {threshold:.3f}."
        )
    return {
        "ask": ask, "question": proposal.question if ask else "",
        "options": proposal.options if ask else [],
        "reason": reason, "scores": dict(proposal.scores),
    }


ASK_THRESHOLD = 0.13


def default_threshold(profile: str) -> float:
    """b-v1/b-v2 gate on the ask score; b-v3 and later gate on the expected gain."""
    return EVPI_MIN_GAIN if profile in EVPI else ASK_THRESHOLD


@dataclass(frozen=True)
class Clarifier:
    threshold: float | None = None
    embeddings: Mapping[str, Sequence[float]] | None = None
    profile: str = DEFAULT_PROFILE

    def __post_init__(self):
        if self.threshold is None:
            object.__setattr__(self, "threshold", default_threshold(self.profile))

    def decide(self, query: Query, candidates: list[Candidate], policy: str = "selective") -> Decision:
        if policy not in POLICIES:
            raise ValueError(f"unknown clarification policy: {policy}")
        proposal = analyze(
            query, candidates, use_graph=policy in {"selective", "always_ask"},
            embeddings=self.embeddings, profile=self.profile,
        )
        return apply_policy(proposal, policy, self.threshold)


DEFAULT = Clarifier()


def decide(query: Query, candidates: list[Candidate], policy: str = "selective") -> Decision:
    return DEFAULT.decide(query, candidates, policy)
