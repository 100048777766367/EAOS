"""Real Hybrid Graph + TF-IDF Vector Retriever with Reciprocal Rank Fusion (ADR-0015).

Combines two deterministic, zero-network retrieval signals:
  1. `vector`: Normalized TF-IDF cosine similarity across live EAOS documents
     (ADRs, Constitution, Policies, `.eaos/` Fix Memory & Lessons, dynamic docs).
  2. `graph`: Structural entity & 1-hop neighbor boost over the live Knowledge Graph.

Fuses rankings via authentic Reciprocal Rank Fusion: `RRF(d) = sum(1 / (60 + rank_i(d)))`.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

_RAW_TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_\-]*[A-Za-z0-9]")
_CAMEL_SPLIT_RE = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
_DELIM_SPLIT_RE = re.compile(r"[_\-]+")
_STOPWORDS: frozenset[str] = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "into",
        "are",
        "was",
        "were",
        "have",
        "has",
        "not",
        "all",
        "any",
        "can",
        "will",
        "must",
    }
)


def _tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for raw in _RAW_TOKEN_RE.findall(text):
        full = raw.lower()
        if full not in _STOPWORDS:
            tokens.append(full)
        seen_subs: set[str] = {full}
        for segment in _DELIM_SPLIT_RE.split(raw):
            if not segment:
                continue
            for piece in _CAMEL_SPLIT_RE.split(segment):
                sub = piece.lower()
                if len(sub) >= 2 and sub not in _STOPWORDS and sub not in seen_subs:
                    seen_subs.add(sub)
                    tokens.append(sub)
    return tokens


@dataclass(frozen=True)
class IndexedCorpusDoc:
    """In-memory indexed knowledge document with optional graph neighborhood."""

    item_id: str
    content: str
    source_type: str = "document"
    source_path: str = ""
    neighbors: tuple[str, ...] = field(default_factory=tuple)


class HybridSearchResult(BaseModel):
    """Ranked result returned by Reciprocal Rank Fusion hybrid retrieval."""

    model_config = ConfigDict(frozen=True)

    item_id: str = "doc_101"
    rrf_score: float = 0.032787
    matched_by: list[str] = Field(default_factory=lambda: ["vector", "graph"])
    content: str = "Retrieved enterprise architecture document"
    source_type: str = "document"
    source_path: str = ""
    vector_score: float = 0.0
    graph_score: float = 0.0


class HybridGraphVectorRetriever:
    """Deterministic TF-IDF Vector + Knowledge Graph RRF Hybrid Retriever."""

    RRF_K: float = 60.0

    def __init__(
        self,
        *,
        root_dir: Path | None = None,
        auto_index_repo: bool = True,
    ) -> None:
        self.root_dir = (root_dir or Path(__file__).resolve().parents[3]).resolve()
        self._auto_index_repo = auto_index_repo
        self._docs: dict[str, IndexedCorpusDoc] = {}
        self._graph_neighbors: dict[str, set[str]] = {}
        self._repo_indexed = False

    def index_document(
        self,
        *,
        item_id: str,
        content: str,
        source_type: str = "document",
        source_path: str = "",
        neighbors: list[str] | tuple[str, ...] = (),
    ) -> None:
        """Add or update a document and its graph neighborhood in the retrieval index."""
        clean_neighbors = tuple(sorted({str(n) for n in neighbors if n}))
        self._docs[item_id] = IndexedCorpusDoc(
            item_id=item_id,
            content=content.strip(),
            source_type=source_type,
            source_path=source_path,
            neighbors=clean_neighbors,
        )
        if clean_neighbors:
            adj = self._graph_neighbors.setdefault(item_id, set())
            for nb in clean_neighbors:
                adj.add(nb)
                self._graph_neighbors.setdefault(nb, set()).add(item_id)

    def sync_from_graph(
        self,
        nodes: list[dict[str, Any]],
        relationships: list[dict[str, Any]],
    ) -> None:
        """Ingest serialized Knowledge Graph nodes and edges into the hybrid index."""
        adj: dict[str, set[str]] = {}
        for rel in relationships:
            src = str(rel.get("source", ""))
            dst = str(rel.get("target", ""))
            if src and dst:
                adj.setdefault(src, set()).add(dst)
                adj.setdefault(dst, set()).add(src)

        for node in nodes:
            nid = str(node.get("id", ""))
            if not nid:
                continue
            label = str(node.get("name", nid))
            cat = str(node.get("category", ""))
            props = node.get("properties", {})
            prop_str = (
                " ".join(f"{k}={v}" for k, v in props.items())
                if isinstance(props, dict)
                else ""
            )
            self.index_document(
                item_id=nid,
                content=f"{nid} {label} [{cat}] {prop_str}".strip(),
                source_type="knowledge_graph",
                source_path=str(props.get("file_path", "")) if isinstance(props, dict) else "",
                neighbors=sorted(adj.get(nid, set())),
            )

    def _ensure_repo_indexed(self) -> None:
        if self._repo_indexed or not self._auto_index_repo:
            return
        self._repo_indexed = True

        # 1. Active ADRs (`docs/adr/*.md`)
        adr_dir = self.root_dir / "docs" / "adr"
        if adr_dir.is_dir():
            for md_file in sorted(adr_dir.glob("*.md")):
                text = md_file.read_text(encoding="utf-8", errors="replace")
                snippet = " ".join(text.split())
                rel = md_file.relative_to(self.root_dir).as_posix()
                adr_key = md_file.stem.split("-")[0] + "-" + md_file.stem.split("-")[1] if "-" in md_file.stem else md_file.stem
                self.index_document(
                    item_id=adr_key.upper(),
                    content=snippet,
                    source_type="adr",
                    source_path=rel,
                    neighbors=("CONSTITUTION-V3",),
                )

        # 2. Policy-as-Code YAML & Rego manifests (`policies/`)
        pol_dir = self.root_dir / "policies"
        if pol_dir.is_dir():
            for pfile in sorted(pol_dir.rglob("*")):
                if not pfile.is_file() or pfile.suffix not in (".yaml", ".yml", ".rego"):
                    continue
                text = pfile.read_text(encoding="utf-8", errors="replace")
                rel = pfile.relative_to(self.root_dir).as_posix()
                prefix = "REGO" if pfile.suffix == ".rego" else "POL"
                self.index_document(
                    item_id=f"{prefix}:{pfile.stem}",
                    content=f"{pfile.parent.name} {pfile.stem} {' '.join(text.splitlines())[:400]}",
                    source_type="policy",
                    source_path=rel,
                    neighbors=("CONSTITUTION-V3", "SVC:eaos-api-gateway"),
                )

        # 3. Persisted `.eaos/` Fix Memory records & Lessons
        for rel_jsonl, stype in (
            (".eaos/fixes/fixes.jsonl", "fix_memory"),
            (".eaos/lessons/lessons.jsonl", "fix_lesson"),
        ):
            jpath = self.root_dir / rel_jsonl
            if not jpath.is_file():
                continue
            for line in jpath.read_text(encoding="utf-8", errors="replace").splitlines():
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                if not isinstance(row, dict):
                    continue
                fid = str(row.get("fix_id") or row.get("lesson_id") or "")
                if not fid:
                    continue
                summary = str(
                    row.get("problem")
                    or row.get("summary")
                    or row.get("root_cause_summary")
                    or ""
                )
                extra = str(row.get("future_guidance") or row.get("lesson") or "")
                comps = row.get("affected_components") or []
                nbs = [f"SVC:{c}" for c in comps] if isinstance(comps, list) else []
                self.index_document(
                    item_id=fid,
                    content=f"{fid} {summary} {extra}".strip()[:500],
                    source_type=stype,
                    source_path=rel_jsonl,
                    neighbors=nbs,
                )

        # 4. Architecture Constitution summary
        const_file = self.root_dir / "ARCHITECTURE_CONSTITUTION.md"
        if const_file.is_file():
            head = " ".join(
                const_file.read_text(encoding="utf-8", errors="replace").splitlines()[:40]
            )[:500]
            self.index_document(
                item_id="CONSTITUTION-V3",
                content=f"EAOS Architecture Constitution Rules R01-R20 {head}",
                source_type="constitution",
                source_path="ARCHITECTURE_CONSTITUTION.md",
            )

    def hybrid_search(self, query: str, top_k: int = 5) -> list[HybridSearchResult]:
        """Run TF-IDF Vector + Knowledge Graph 1-hop RRF retrieval over indexed corpus."""
        self._ensure_repo_indexed()
        limit = max(1, min(top_k, 50))
        q_tokens = _tokenize(query)
        if not self._docs:
            return []

        doc_list = list(self._docs.values())
        total_docs = len(doc_list)

        # Build TF-IDF vectors for all indexed documents
        doc_tfs: dict[str, Counter[str]] = {}
        df: Counter[str] = Counter()
        for doc in doc_list:
            toks = _tokenize(f"{doc.item_id} {doc.content} {doc.source_type}")
            tf = Counter(toks)
            doc_tfs[doc.item_id] = tf
            for term in tf:
                df[term] += 1

        def idf(term: str) -> float:
            return math.log((total_docs + 1.0) / (df.get(term, 0) + 1.0)) + 1.0

        q_tf = Counter(q_tokens)
        q_vec = {t: cnt * idf(t) for t, cnt in q_tf.items()}
        q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

        # Signal 1: Vector Cosine Similarity
        vector_scores: dict[str, float] = {}
        for doc in doc_list:
            tf = doc_tfs[doc.item_id]
            dot = sum(q_vec[t] * (tf[t] * idf(t)) for t in q_vec if t in tf)
            if dot <= 0.0:
                continue
            d_norm = math.sqrt(sum((cnt * idf(t)) ** 2 for t, cnt in tf.items())) or 1.0
            vector_scores[doc.item_id] = round(dot / (q_norm * d_norm), 6)

        # Signal 2: Graph Structural + 1-hop Neighbor Boost
        q_set = set(q_tokens)
        direct_hits: dict[str, float] = {}
        for doc in doc_list:
            id_tokens = set(_tokenize(doc.item_id))
            overlap = len(q_set & id_tokens)
            if overlap > 0:
                direct_hits[doc.item_id] = overlap / max(1, len(q_set))

        graph_scores: dict[str, float] = {}
        for doc in doc_list:
            base = direct_hits.get(doc.item_id, 0.0)
            neighbors = self._graph_neighbors.get(doc.item_id, set()) | set(doc.neighbors)
            neighbor_boost = 0.0
            for nb in neighbors:
                if nb in vector_scores:
                    neighbor_boost += 0.35 * vector_scores[nb]
                elif nb in direct_hits:
                    neighbor_boost += 0.35 * direct_hits[nb]
            total_graph = round(base + min(1.0, neighbor_boost), 6)
            if total_graph > 0.0:
                graph_scores[doc.item_id] = total_graph

        # Rank both lists independently for authentic Reciprocal Rank Fusion
        vec_ranked = sorted(vector_scores, key=lambda k: (-vector_scores[k], k))
        graph_ranked = sorted(graph_scores, key=lambda k: (-graph_scores[k], k))

        vec_rank_map = {doc_id: idx for idx, doc_id in enumerate(vec_ranked, start=1)}
        graph_rank_map = {doc_id: idx for idx, doc_id in enumerate(graph_ranked, start=1)}

        candidates = set(vec_rank_map) | set(graph_rank_map)
        scored: list[tuple[float, str]] = []
        for doc_id in candidates:
            rrf = 0.0
            if doc_id in vec_rank_map:
                rrf += 1.0 / (self.RRF_K + vec_rank_map[doc_id])
            if doc_id in graph_rank_map:
                rrf += 1.0 / (self.RRF_K + graph_rank_map[doc_id])
            scored.append((round(rrf, 6), doc_id))

        scored.sort(key=lambda pair: (-pair[0], pair[1]))

        results: list[HybridSearchResult] = []
        for rrf_val, doc_id in scored[:limit]:
            doc = self._docs[doc_id]
            matched: list[str] = []
            if doc_id in vec_rank_map:
                matched.append("vector")
            if doc_id in graph_rank_map:
                matched.append("graph")
            results.append(
                HybridSearchResult(
                    item_id=doc.item_id,
                    rrf_score=rrf_val,
                    matched_by=matched,
                    content=doc.content[:320],
                    source_type=doc.source_type,
                    source_path=doc.source_path,
                    vector_score=vector_scores.get(doc_id, 0.0),
                    graph_score=graph_scores.get(doc_id, 0.0),
                )
            )
        return results
