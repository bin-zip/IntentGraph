"""One clarification per run, immutable candidate pools, and replayable logs."""

from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from threading import RLock
from time import perf_counter
from uuid import uuid4

from intentgraph.reranking import CONFIG, rerank, validate_inputs, validate_option
from intentgraph.clarification import DEFAULT as DEFAULT_CLARIFIER
from intentgraph.insight import concept_map
from app.translation import HAN, TranslationError

METHODS = ("selective", "always_ask", "semantic_only", "no_ask", "no_ask_rerank")


class StateError(ValueError):
    """The request does not belong to an available interaction state."""


def validate_decision(decision, candidates):
    if not isinstance(decision, dict) or set(decision) != {"ask", "question", "options", "reason", "scores"}:
        raise ValueError("invalid Decision fields")
    if type(decision["ask"]) is not bool or not isinstance(decision["options"], list):
        raise ValueError("invalid Decision types")
    if not all(isinstance(decision[key], str) for key in ("question", "reason")):
        raise ValueError("question and reason must be text")
    if not isinstance(decision["scores"], dict) or any(
        not isinstance(k, str) or type(v) not in (int, float) or not isfinite(v)
        for k, v in decision["scores"].items()
    ):
        raise ValueError("decision scores must be finite numbers")
    if decision["ask"]:
        if not decision["question"].strip() or not 2 <= len(decision["options"]) <= 3:
            raise ValueError("asking requires a question and two or three options")
    elif decision["question"] or decision["options"]:
        raise ValueError("a no-ask decision must have empty question and options")
    option_ids = set()
    for option in decision["options"]:
        validate_option(option, candidates)
        if option["option_id"] in option_ids:
            raise ValueError("option IDs must be unique")
        option_ids.add(option["option_id"])


def direct_decision(reason):
    return {"ask": False, "question": "", "options": [], "reason": reason, "scores": {}}


class Workflow:
    def __init__(self, backend, log_directory, *, ranker=rerank, clock=perf_counter, code_version="unknown", translator=None, online_backend=None):
        self.backend = backend
        self.backends = {backend.mode: backend}
        if online_backend is not None:
            self.backends[online_backend.mode] = online_backend
        self.translator = translator
        self.directory = Path(log_directory)
        self.ranker = ranker
        self.clock = clock
        self.code_version = code_version
        self.retrieval_profile = getattr(backend, "retrieval_profile", None)
        self.config_version = self._config_version(backend)
        self.runs = {}
        self.wait_started = {}
        self.lock = RLock()

    def _config_version(self, backend):
        versioned = {"reranker": CONFIG, "retrieval_profile": getattr(backend, "retrieval_profile", None),
                     "translator": self.translator.version if self.translator else None,
                     "clarifier": {"profile": DEFAULT_CLARIFIER.profile, "threshold": DEFAULT_CLARIFIER.threshold}}
        return "c-app-v1-" + sha256(json.dumps(versioned, sort_keys=True).encode()).hexdigest()[:12]

    def _save(self, run):
        self.directory.mkdir(parents=True, exist_ok=True)
        target = self.directory / (run["run_id"] + ".json")
        temporary = target.with_suffix(".tmp")
        temporary.write_text(json.dumps(run, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        temporary.replace(target)

    def _timed(self, run, name, function):
        started = self.clock()
        try:
            return function()
        finally:
            run["timings_ms"][name] = round((self.clock() - started) * 1000, 3)

    def _rank(self, run, option):
        ranking = self._timed(run, "reranking", lambda: self.ranker(
            deepcopy(run["query"]), deepcopy(run["candidates"]), deepcopy(option)))
        if not isinstance(ranking, list) or any(
            not isinstance(row, dict) or set(row) != {"paper_id", "score"}
            or not isinstance(row["paper_id"], str) or type(row["score"]) not in (int, float)
            or not isfinite(row["score"]) for row in ranking
        ):
            raise ValueError("reranker returned invalid RankedPaper records")
        ids = [row["paper_id"] for row in ranking]
        if len(ids) != len(run["candidate_ids"]) or set(ids) != set(run["candidate_ids"]):
            raise ValueError("reranking must preserve the full candidate pool exactly once")
        run["ranking"] = ranking
        run["final_order"] = ids

    def _finish(self, run):
        run["timings_ms"]["system_total"] = round(sum(run["timings_ms"].get(k, 0) for k in (
            "retrieval", "decision", "reranking", "translation")), 3)
        run["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._save(run)
        return deepcopy(run)

    def begin(self, text, method="selective", previous_run_id=None, source=None):
        if not isinstance(text, str) or not text.strip() or len(text) > 2000:
            raise ValueError("请输入 1–2000 个字符的检索需求。")
        if method not in METHODS:
            raise ValueError("未知检索策略。")
        if source is not None and (not isinstance(source, str) or source not in self.backends):
            raise ValueError("当前服务未启用这个论文来源。")
        backend = self.backends[source or self.backend.mode]
        with self.lock:
            if previous_run_id is not None:
                previous = self.runs.get(previous_run_id)
                if previous and previous["status"] == "awaiting_choice":
                    previous["status"] = "cancelled"
                    previous["timings_ms"]["user_wait"] = round((self.clock() - self.wait_started.pop(previous_run_id)) * 1000, 3)
                    self._finish(previous)
            input_text = text.strip()
            translation_ms = 0.0
            search_text = input_text
            if HAN.search(input_text):
                if self.translator is None:
                    raise TranslationError("中文查询需要启用本地翻译，请先安装翻译模型后重启服务。")
                started = self.clock()
                search_text = self.translator.to_english(input_text)
                translation_ms = round((self.clock() - started) * 1000, 3)
            query = backend.query(search_text)
            validate_inputs(query, [])
            run_id = uuid4().hex
            run = {
                "schema_version": "0.1", "run_id": run_id, "query": deepcopy(query), "method": method,
                "input_text": input_text, "translation": {
                    "applied": search_text != input_text, "search_text": search_text,
                    "engine": self.translator.version if self.translator else None,
                    "labels_zh": {}, "warning": None,
                },
                "dataset_version": backend.dataset_version, "data_mode": backend.mode,
                "synthetic": backend.mode == "synthetic", "code_version": self.code_version,
                "config_version": self._config_version(backend), "retrieval_profile": getattr(backend, "retrieval_profile", None),
                "retrieval_metadata": deepcopy(getattr(backend, "retrieval_metadata", {})),
                "reranker_config": dict(CONFIG), "pools_sha256": backend.pools_sha256,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "candidate_ids": [], "initial_order": [], "final_order": [], "candidates": [],
                "decision": None, "choice": None, "ranking": None,
                "timings_ms": {"retrieval": 0, "decision": 0, "reranking": 0, "user_wait": 0, "translation": translation_ms},
                "status": "running", "error": None,
            }
            self.runs[run_id] = run
            try:
                candidates = self._timed(run, "retrieval", lambda: backend.retrieve(deepcopy(query)))
                validate_inputs(query, candidates)
                if backend.mode == "acemap":
                    snapshot = sha256(json.dumps(candidates, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
                    run["dataset_version"] = "acemap-snapshot-" + snapshot
                    run["retrieval_metadata"].update({"candidates_sha256": snapshot,
                        "missing_abstracts": sum(not row["paper"]["abstract"].strip() for row in candidates)})
                run["candidates"] = deepcopy(candidates)
                run["candidate_ids"] = [row["paper"]["paper_id"] for row in candidates]
                run["initial_order"] = list(run["candidate_ids"])
                if not candidates:
                    run["decision"] = direct_decision("没有候选论文，直接显示空结果。")
                    run["status"] = "empty"
                elif method in ("no_ask", "no_ask_rerank"):
                    run["decision"] = direct_decision("当前对照策略不进行澄清。")
                    if method == "no_ask_rerank":
                        self._rank(run, None)
                    else:
                        run["final_order"] = list(run["initial_order"])
                    run["status"] = "success"
                else:
                    decision = self._timed(run, "decision", lambda: backend.decide(
                        deepcopy(query), deepcopy(candidates), method))
                    validate_decision(decision, candidates)
                    run["decision"] = deepcopy(decision)
                    if self.translator and decision["ask"]:
                        started = self.clock()
                        try:
                            run["translation"]["labels_zh"] = self.translator.labels(decision)
                        except TranslationError as error:
                            run["translation"]["warning"] = str(error)
                        finally:
                            run["timings_ms"]["translation"] += round((self.clock() - started) * 1000, 3)
                    if decision["ask"]:
                        run["status"] = "awaiting_choice"
                        self.wait_started[run_id] = self.clock()
                    else:
                        run["status"] = "success"
                        run["final_order"] = list(run["initial_order"])
            except Exception as error:
                run["status"] = "error"
                run["error"] = {"type": type(error).__name__, "message": str(error)}
            return self._finish(run)

    def choose(self, run_id, action, option_id=None):
        if action not in ("select", "skip", "overview"):
            raise ValueError("未知选择动作。")
        if (action == "select" and (not isinstance(option_id, str) or not option_id)) or (action != "select" and option_id is not None):
            raise ValueError("选择需要有效选项；跳过或全貌不能附带选项。")
        choice = {"action": action, "option_id": option_id}
        with self.lock:
            run = self.runs.get(run_id)
            if run is None:
                raise StateError("这次查询不存在或服务已重启，请重新搜索。")
            if run["status"] == "success" and run["choice"] == choice:
                return deepcopy(run)
            if run["status"] != "awaiting_choice":
                raise StateError("这次查询已结束，请重新搜索后再选择。")
            option = next((item for item in run["decision"]["options"] if item["option_id"] == option_id), None)
            if action == "select" and option is None:
                raise ValueError("选项不属于当前问题，请重新选择。")
            run["choice"] = choice
            run["timings_ms"]["user_wait"] = round((self.clock() - self.wait_started.pop(run_id)) * 1000, 3)
            try:
                if action == "select":
                    self._rank(run, option)
                else:
                    run["final_order"] = list(run["initial_order"])
                run["status"] = "success"
            except Exception as error:
                run["status"] = "error"
                run["error"] = {"type": type(error).__name__, "message": str(error)}
            return self._finish(run)

    def get(self, run_id):
        with self.lock:
            if run_id not in self.runs:
                raise StateError("查询记录不存在或服务已重启。")
            return deepcopy(self.runs[run_id])

    def insight(self, run_id):
        """Explanatory extras for the page: never written into the run log or ranking.

        Previews rerank the same pool for every option so the page can show
        what each answer would change before the user picks one.
        """
        run = self.get(run_id)
        if not run["candidates"]:
            raise StateError("这次查询没有候选论文，无法生成意图图谱。")
        decision = run["decision"] or {}
        previews = {}
        for option in decision.get("options", []):
            ranking = self.ranker(deepcopy(run["query"]), deepcopy(run["candidates"]), deepcopy(option))
            previews[option["option_id"]] = [row["paper_id"] for row in ranking]
        try:
            graph = concept_map(run["query"], run["candidates"], decision, profile=DEFAULT_CLARIFIER.profile)
        except ValueError:
            graph = {"papers": [], "concepts": [], "edges": []}
        return {
            "run_id": run_id, "graph": graph, "previews": previews,
            "scores": decision.get("scores", {}), "threshold": DEFAULT_CLARIFIER.threshold,
            "profile": DEFAULT_CLARIFIER.profile, "method": run["method"],
        }

    def export_evaluation(self, run_id):
        run = self.get(run_id)
        if run["synthetic"] or not run["pools_sha256"]:
            raise StateError("需要经过校验的真实固定候选池，才能导出 A 的评测输入。")
        if run["status"] not in ("success", "error", "empty"):
            raise StateError("查询尚未完成，不能作为正式运行结果导出。")
        return {"method": run["method"], "pools_sha256": run["pools_sha256"], "records": [{
            "query_id": run["query"]["query_id"], "status": run["status"],
            "asked": run["decision"]["ask"] if run["decision"] is not None else None,
            "final_order": run["final_order"],
        }]}
