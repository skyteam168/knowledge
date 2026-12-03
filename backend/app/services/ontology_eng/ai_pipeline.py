"""Four-round AI modeling parse: structure a document, index evidence, call a model.

The model is a replaceable protocol so tests can run a fake without a live gateway.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from typing import Any, Protocol

from app.llm.base import ChatMessage
from app.llm.gateway import LLMGateway
from app.services.ingest.parsers.base import ParseError
from app.services.ingest.parsers.office import CsvParser
from app.services.ingest.parsers.text import HtmlParser, MarkdownParser, PlainTextParser
from app.services.ingest.sections import Block, ParsedDocument, Section

_JSON_OBJECT = re.compile(r"\{.*\}", re.DOTALL)
_TEXT_LIMIT = 4000
_THINKING_LIMIT = 16000
_SUMMARY_LIMIT = 1000
_PROMPT_ITEMS = 120
_PROMPT_TEXT = 500

ROUND_KINDS: dict[int, frozenset[str]] = {
    1: frozenset({"goal", "term", "enum"}),
    2: frozenset({"type"}),
    3: frozenset({"attribute", "relation"}),
    4: frozenset({"axiom", "data_rule"}),
}


@dataclass(frozen=True)
class RoundSpec:
    no: int
    key: str
    title: str
    kinds: frozenset[str]


ROUNDS: tuple[RoundSpec, ...] = (
    RoundSpec(1, "goals_terms_enums", "目标、术语、枚举", ROUND_KINDS[1]),
    RoundSpec(2, "type_skeleton", "类型骨架", ROUND_KINDS[2]),
    RoundSpec(3, "attrs_relations", "属性与关系", ROUND_KINDS[3]),
    RoundSpec(4, "axioms_rules", "公理与数据规则", ROUND_KINDS[4]),
)


@dataclass
class EvidenceItem:
    ref: str
    kind: str
    file_name: str
    page: int | None
    chapter: str | None
    paragraph_index: int | None
    text: str


@dataclass
class CandidateDraft:
    kind: str
    name: str
    payload: dict[str, Any]
    evidence_refs: list[str]


@dataclass
class ParsedRound:
    summary: str
    thinking: str
    candidates: list[CandidateDraft]
    error: str | None


class AiRoundModel(Protocol):
    @property
    def model_name(self) -> str: ...

    async def complete(self, *, round_no: int, system: str, user: str) -> str: ...


class GatewayAiRoundModel:
    """Production model: one non-streaming chat completion per round."""

    def __init__(self, gateway: LLMGateway) -> None:
        self._gateway = gateway

    @property
    def model_name(self) -> str:
        return self._gateway.chat.model

    async def complete(self, *, round_no: int, system: str, user: str) -> str:
        del round_no
        result = await self._gateway.complete(
            [
                ChatMessage(role="system", content=system),
                ChatMessage(role="user", content=user),
            ]
        )
        return result.content


def _clip(text: str, limit: int) -> str:
    body = " ".join(text.split())
    return body[:limit]


def _parse_document(file_name: str, content: bytes) -> ParsedDocument:
    suffix = ""
    if "." in file_name:
        suffix = "." + file_name.rsplit(".", 1)[-1].lower()
    if suffix in {".md", ".markdown"}:
        return MarkdownParser().parse(content, file_name)
    if suffix in {".html", ".htm"}:
        return HtmlParser().parse(content, file_name)
    if suffix == ".csv":
        return CsvParser().parse(content, file_name)
    if suffix == ".pdf":
        from app.services.ingest.parsers.pdf import BasicPdfParser

        return BasicPdfParser(None).parse(content, file_name)
    if suffix in {".docx", ".doc"}:
        from app.services.ingest.parsers.office import WordParser

        return WordParser().parse(content, file_name)
    if suffix in {".xlsx", ".xls", ".xlsm"}:
        from app.services.ingest.parsers.office import ExcelParser

        return ExcelParser().parse(content, file_name)
    return PlainTextParser().parse(content, file_name)


def _push(
    rows: list[dict[str, Any]],
    kind: str,
    text: str,
    *,
    page: int | None = None,
    chapter: str | None = None,
    paragraph_index: int | None = None,
) -> None:
    body = _clip(text, _TEXT_LIMIT)
    if not body and kind not in {"file", "page"}:
        return
    rows.append(
        {
            "kind": kind,
            "text": body or kind,
            "page": page,
            "chapter": chapter[:512] if chapter else None,
            "paragraph_index": paragraph_index,
        }
    )


def _walk(
    section: Section,
    chapter: str | None,
    rows: list[dict[str, Any]],
    seen_pages: set[int],
    paragraph_no: list[int],
) -> None:
    current = chapter
    if section.title and section.level > 0:
        title = section.title.strip()
        current = f"{chapter} / {title}" if chapter else title
        _push(
            rows,
            "chapter",
            title,
            page=section.location.page,
            chapter=current,
        )
    for block in section.blocks:
        _push_block(block, current, rows, seen_pages, paragraph_no)
    for child in section.children:
        _walk(child, current, rows, seen_pages, paragraph_no)


def _push_block(
    block: Block,
    chapter: str | None,
    rows: list[dict[str, Any]],
    seen_pages: set[int],
    paragraph_no: list[int],
) -> None:
    page = block.location.page
    if page is not None and page not in seen_pages:
        seen_pages.add(page)
        _push(rows, "page", f"page {page}", page=page, chapter=chapter)
    if block.kind == "table":
        _push(rows, "table", block.content, page=page, chapter=chapter)
        return
    paragraph_no[0] += 1
    _push(
        rows,
        "paragraph",
        block.content,
        page=page,
        chapter=chapter,
        paragraph_index=paragraph_no[0],
    )


def index_document(file_name: str, document: ParsedDocument) -> list[EvidenceItem]:
    rows: list[dict[str, Any]] = []
    seen_pages: set[int] = set()
    _push(rows, "file", file_name)
    _walk(document.root, None, rows, seen_pages, [0])
    if not seen_pages:
        for row in rows:
            if row["kind"] != "file" and row["page"] is None:
                row["page"] = 1
        rows.insert(
            1,
            {
                "kind": "page",
                "text": "page 1",
                "page": 1,
                "chapter": None,
                "paragraph_index": None,
            },
        )
    items = [
        EvidenceItem(
            ref=f"e{index}",
            kind=row["kind"],
            file_name=file_name[:256],
            page=row["page"],
            chapter=row["chapter"],
            paragraph_index=row["paragraph_index"],
            text=row["text"],
        )
        for index, row in enumerate(rows, start=1)
    ]
    if not any(item.kind in {"paragraph", "table", "chapter"} for item in items):
        raise ValueError("No text content could be extracted")
    return items


def structure_document(file_name: str, content: bytes) -> list[EvidenceItem]:
    try:
        document = _parse_document(file_name, content)
    except ParseError as exc:
        raise ValueError(str(exc)) from exc
    return index_document(file_name, document)


def system_prompt(spec: RoundSpec) -> str:
    kinds = ", ".join(sorted(spec.kinds))
    return (
        "你是本体建模助手。只输出一个 JSON 对象，不要 markdown。\n"
        "字段：thinking（本轮思考过程）、summary（一两句摘要）、candidates（数组）。\n"
        "每个 candidate 含 kind、name、payload（对象）、evidence_refs（证据编号数组）。\n"
        f"本轮只允许这些 kind：{kinds}。\n"
        "evidence_refs 必须来自输入中的证据编号，不要编造。"
    )


def user_prompt(
    spec: RoundSpec,
    evidence: list[EvidenceItem],
    prior: list[CandidateDraft],
) -> str:
    lines: list[str] = []
    for item in evidence[:_PROMPT_ITEMS]:
        page = item.page if item.page is not None else "-"
        chapter = item.chapter or "-"
        text = item.text.replace("\n", " ")[:_PROMPT_TEXT]
        lines.append(f"[{item.ref} {item.kind} page={page} chapter={chapter}] {text}")
    if prior:
        earlier = "\n".join(
            f"- {item.kind} {item.name} [{','.join(item.evidence_refs)}]" for item in prior
        )
    else:
        earlier = "(none)"
    body = "\n".join(lines)
    return f"第 {spec.no} 轮：{spec.title}\n\n证据：\n{body}\n\n已有候选：\n{earlier}"


def parse_round_output(
    raw: str, allowed: frozenset[str], known_refs: set[str]
) -> ParsedRound:
    match = _JSON_OBJECT.search(raw or "")
    if match is None:
        return ParsedRound("", (raw or "")[:_THINKING_LIMIT], [], "Model output is not JSON")
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return ParsedRound("", (raw or "")[:_THINKING_LIMIT], [], "Model output is not JSON")
    if not isinstance(data, dict):
        return ParsedRound("", "", [], "Model output is not a JSON object")
    thinking = str(data.get("thinking") or "")[:_THINKING_LIMIT]
    summary = str(data.get("summary") or "")[:_SUMMARY_LIMIT]
    raw_candidates = data.get("candidates", [])
    if not isinstance(raw_candidates, list):
        return ParsedRound(summary, thinking, [], "candidates must be a list")
    drafts: list[CandidateDraft] = []
    for item in raw_candidates:
        draft = _candidate(item, allowed, known_refs)
        if draft is not None:
            drafts.append(draft)
    if not summary:
        summary = f"{len(drafts)} candidates"
    return ParsedRound(summary, thinking, drafts, None)


def _candidate(
    item: Any, allowed: frozenset[str], known_refs: set[str]
) -> CandidateDraft | None:
    if not isinstance(item, dict):
        return None
    kind = str(item.get("kind") or "").strip()
    if kind not in allowed:
        return None
    payload = item.get("payload")
    if not isinstance(payload, dict):
        payload = {}
    name = str(item.get("name") or payload.get("name") or payload.get("question") or "")
    name = name.strip()
    if not name:
        return None
    refs: list[str] = []
    raw_refs = item.get("evidence_refs") or []
    if isinstance(raw_refs, list):
        for ref in raw_refs:
            token = str(ref).strip()
            if token in known_refs and token not in refs:
                refs.append(token)
    return CandidateDraft(kind=kind, name=name[:256], payload=payload, evidence_refs=refs)


def elapsed_ms(started: float) -> int:
    return max(0, round((time.perf_counter() - started) * 1000))


def is_timeout(exc: BaseException) -> bool:
    if isinstance(exc, TimeoutError):
        return True
    message = str(exc).lower()
    return "timed out" in message or "timeout" in message
