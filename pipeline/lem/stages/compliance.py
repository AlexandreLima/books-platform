"""Revisão automática de conformidade (substitui o checklist manual no pipeline diário).

Duas fases, cada uma grava `out/compliance-<fase>.json`:

- `script` (antes da narração): honestidade sobre a origem (sem experiência pessoal inventada em ai_draft),
  fontes, promessas perigosas, repetição em relação aos vídeos anteriores e o parecer do LLM sobre
  conteúdo inautêntico, direitos autorais, desinformação e adequação para anunciantes.
- `final` (vídeo pronto, antes do upload): duração, divulgação de afiliado (Amazon Associados/CONAR),
  aviso e marcação de mídia sintética, crédito de música, títulos e o parecer do LLM sobre os metadados.

`blocker` impede o vídeo de seguir; `warning` fica registrado. No modo free o LLM não roda (só as checagens
determinísticas) e o relatório avisa que a revisão por IA ficou de fora.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from .. import config
from ..config import PROMPTS_DIR, load_config, project_dir
from ..io import book_path, load_book, load_script, write_json
from ..models import Book, ComplianceIssue, Script, Timeline, count_words
from ..providers.llm import get_llm
from .metadata import FINANCE_NOTICE, is_finance

Phase = Literal["script", "final"]

FAKE_EXPERIENCE = re.compile(
    r"\b(quando (eu )?li|eu li|li (esse|este) livro|mudou (a )?minha vida|na minha experi[eê]ncia|"
    r"eu apliquei|apliquei (isso|na minha)|me transformou|minha leitura)\b",
    re.IGNORECASE,
)
RISKY_PROMISES = re.compile(
    r"\b(garantid[oa]s?|fique rico|ficar rico|enriquecer r[aá]pido|renda passiva garantida|sem risco|"
    r"cura(r)? (a|o|de)|100% (garantido|certo|eficaz))\b",
    re.IGNORECASE,
)
AMAZON_DISCLOSURE = re.compile(r"associad[oa] da amazon", re.IGNORECASE)
AFFILIATE_HOSTS = re.compile(r"^https://(amzn\.to|www\.amazon\.com\.br|amazon\.com\.br)/", re.IGNORECASE)
PRICE_TALK = re.compile(r"(R\$\s?\d|desconto|promo[cç][aã]o|oferta por tempo)", re.IGNORECASE)
SIMILARITY_BLOCK = 0.5
SIMILARITY_WARN = 0.3
RECENT_VIDEOS = 15


@dataclass
class ComplianceReport:
    slug: str
    phase: Phase
    issues: list[ComplianceIssue] = field(default_factory=list)
    summary: str = ""
    llm_reviewed: bool = False
    path: Path | None = None

    @property
    def blockers(self) -> list[ComplianceIssue]:
        return [i for i in self.issues if i.severity == "blocker"]

    @property
    def passed(self) -> bool:
        return not self.blockers

    def feedback(self) -> str:
        """Lista de correções para o roteirista (usada para regenerar o roteiro)."""
        return "\n".join(f"- [{i.policy}] {i.evidence} → {i.fix}" for i in self.blockers)

    def to_dict(self) -> dict[str, Any]:
        return {
            "slug": self.slug,
            "phase": self.phase,
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "passed": self.passed,
            "llm_reviewed": self.llm_reviewed,
            "summary": self.summary,
            "issues": [i.model_dump() for i in self.issues],
        }


def report_path(slug: str, phase: Phase) -> Path:
    return project_dir(slug) / "out" / f"compliance-{phase}.json"


def issue(policy: str, severity: str, evidence: str, fix: str) -> ComplianceIssue:
    return ComplianceIssue(policy=policy, severity=severity, evidence=evidence[:300], fix=fix)


# --------------------------------------------------------------------------- repetição


def _shingles(text: str, n: int = 3) -> set[str]:
    words = re.findall(r"[\wÀ-ÿ]+", text.lower())
    return {" ".join(words[i : i + n]) for i in range(max(0, len(words) - n + 1))}


def similarity(a: str, b: str) -> float:
    sa, sb = _shingles(a), _shingles(b)
    return len(sa & sb) / len(sa | sb) if sa and sb else 0.0


def previous_scripts(slug: str, limit: int = RECENT_VIDEOS) -> list[tuple[str, Script]]:
    """Roteiros aprovados de outros livros, do mais recente para o mais antigo."""
    found: list[tuple[float, str, Script]] = []
    for path in config.PROJECTS_DIR.glob("*/script.json"):
        other = path.parent.name
        if other == slug:
            continue
        try:
            script = Script.model_validate_json(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if script.status == "approved":
            found.append((path.stat().st_mtime, other, script))
    found.sort(key=lambda x: x[0], reverse=True)
    return [(s, sc) for _, s, sc in found[:limit]]


def repetition_issues(script: Script, previous: list[tuple[str, Script]]) -> list[ComplianceIssue]:
    issues: list[ComplianceIssue] = []
    hook = script.scenes[0].narration
    body = " ".join(s.spoken_text for s in script.scenes)
    opening = " ".join(hook.lower().split()[:4])
    for other_slug, other in previous:
        other_body = " ".join(s.spoken_text for s in other.scenes)
        sim = max(similarity(body, other_body), similarity(script.personal_take, other.personal_take))
        if sim >= SIMILARITY_BLOCK:
            issues.append(
                issue(
                    "YouTube: conteúdo inautêntico/repetitivo",
                    "blocker",
                    f"{sim:.0%} de trechos iguais ao vídeo '{other_slug}'",
                    "Reescreva com outro ângulo, exemplos e frases próprias deste livro.",
                )
            )
        elif sim >= SIMILARITY_WARN:
            issues.append(
                issue(
                    "YouTube: conteúdo inautêntico/repetitivo",
                    "warning",
                    f"{sim:.0%} de trechos iguais ao vídeo '{other_slug}'",
                    "Varie as frases de transição e o CTA.",
                )
            )
        if opening and " ".join(other.scenes[0].narration.lower().split()[:4]) == opening:
            issues.append(
                issue(
                    "YouTube: conteúdo inautêntico/repetitivo",
                    "blocker",
                    f"o gancho começa igual ao de '{other_slug}': '{opening}…'",
                    "Abra o vídeo com uma pergunta, dado ou situação diferente.",
                )
            )
    recent_themes = [other.theme_id for _, other in previous[:2]]
    if len(recent_themes) == 2 and all(t == script.theme_id for t in recent_themes):
        issues.append(
            issue(
                "YouTube: conteúdo inautêntico/repetitivo",
                "warning",
                f"tema visual '{script.theme_id}' repetido pelo 3º vídeo seguido",
                "Escolha outro theme_id para variar a identidade visual.",
            )
        )
    return issues


# --------------------------------------------------------------------------- fase script


def script_issues(book: Book | None, script: Script) -> list[ComplianceIssue]:
    issues: list[ComplianceIssue] = []
    texts = [(s.id, s.spoken_text) for s in script.scenes] + [("personal_take", script.personal_take)]
    ai_draft = book is not None and book.content_origin == "ai_draft"
    for where, text in texts:
        if ai_draft and (m := FAKE_EXPERIENCE.search(text)):
            issues.append(
                issue(
                    "Honestidade: experiência pessoal inventada (conteúdo inautêntico)",
                    "blocker",
                    f"{where}: '{m.group(0)}'",
                    "Troque por análise do canal ('o ponto forte do livro é…', 'a crítica mais comum é…').",
                )
            )
        if m := RISKY_PROMISES.search(text):
            issues.append(
                issue(
                    "Desinformação/promessa de resultado",
                    "blocker",
                    f"{where}: '{m.group(0)}'",
                    "Remova a promessa; fale em possibilidades e cite a ideia do autor.",
                )
            )
    if ai_draft and book is not None and len(book.sources) < 2:
        issues.append(
            issue(
                "Precisão: fontes da pesquisa",
                "warning" if book.sources else "blocker",
                f"{len(book.sources)} fonte(s) em book.yaml",
                "Pesquise de novo (lem research) até ter pelo menos 2 fontes confiáveis.",
            )
        )
    low = [s.id for s in script.scenes if s.confidence == "low"]
    if low:
        issues.append(
            issue(
                "Precisão: afirmação não confirmada",
                "warning",
                f"cenas com confiança baixa: {', '.join(low)}",
                "Confirme o fato ou reformule sem afirmá-lo.",
            )
        )
    quote_words = sum(count_words(s.quote or "") for s in script.scenes)
    if quote_words and book is not None and not book.public_domain and quote_words > 40:
        issues.append(
            issue(
                "Direitos autorais: citações",
                "warning",
                f"{quote_words} palavras citadas literalmente",
                "Mantenha as citações curtas e creditadas; prefira paráfrase.",
            )
        )
    return issues


# --------------------------------------------------------------------------- fase final


def final_issues(slug: str, script: Script, book: Book | None, cfg: dict[str, Any]) -> list[ComplianceIssue]:
    issues: list[ComplianceIssue] = []
    out = project_dir(slug) / "out"
    tl_path = project_dir(slug) / "timeline.json"
    if tl_path.exists():
        tl = Timeline.model_validate_json(tl_path.read_text(encoding="utf-8"))
        seconds = tl.duration_frames / tl.fps
        main = cfg.get("video", {}).get("main", {})
        lo, hi = float(main.get("min_duration_s", 180)), float(main.get("max_duration_s", 300))
        if not lo <= seconds <= hi:
            issues.append(
                issue(
                    "Formato do canal: duração",
                    "blocker",
                    f"vídeo com {seconds:.1f} s (faixa {lo:.0f}–{hi:.0f} s)",
                    "Ajuste o tamanho do roteiro (450–750 palavras) e gere de novo.",
                )
            )
    else:
        issues.append(issue("Pipeline", "blocker", "timeline.json não existe", f"Rode lem timeline {slug}"))

    meta_path = out / "metadata.json"
    if not meta_path.exists():
        issues.append(issue("Pipeline", "blocker", "out/metadata.json não existe", f"Rode lem metadata {slug}"))
        return issues
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    description = meta["main"]["description"]
    affiliate = script.affiliate_link or (book.affiliate_link if book else None)
    if affiliate:
        if not AFFILIATE_HOSTS.match(affiliate):
            issues.append(
                issue(
                    "Amazon Associados: link",
                    "blocker",
                    affiliate,
                    "Use o link do Associados (amzn.to ou amazon.com.br) gerado no painel do programa.",
                )
            )
        if not AMAZON_DISCLOSURE.search(description):
            issues.append(
                issue(
                    "Amazon Associados / CONAR: divulgação",
                    "blocker",
                    "descrição sem a declaração de Associado da Amazon",
                    "Inclua 'Como Associado da Amazon, ganho com compras qualificadas.' junto ao link.",
                )
            )
        if m := PRICE_TALK.search(description):
            issues.append(
                issue(
                    "Amazon Associados: preços",
                    "blocker",
                    f"descrição menciona '{m.group(0)}'",
                    "Remova preços e promoções (o contrato proíbe exibir preço fora da API oficial).",
                )
            )
    if book is not None and is_finance(book.category) and FINANCE_NOTICE.split(":")[0] not in description:
        issues.append(
            issue(
                "Finanças: aviso de conteúdo educativo",
                "blocker",
                f"livro de '{book.category}' sem o aviso na descrição",
                f"Inclua na descrição: '{FINANCE_NOTICE}' (rode lem metadata de novo).",
            )
        )
    if not cfg.get("youtube", {}).get("synthetic_media", True):
        issues.append(
            issue(
                "YouTube: conteúdo alterado ou sintético",
                "blocker",
                "youtube.synthetic_media = false com narração por IA",
                "Volte youtube.synthetic_media para true no config.yaml.",
            )
        )
    if "gerada por IA" not in description:
        issues.append(
            issue(
                "YouTube: conteúdo alterado ou sintético",
                "warning",
                "descrição sem o aviso de narração por IA",
                "Mantenha a linha '🎙️ Narração gerada por IA.' na descrição.",
            )
        )
    for title in meta["main"]["titles"]:
        letters = [c for c in title if c.isalpha()]
        if letters and sum(c.isupper() for c in letters) / len(letters) > 0.6:
            issues.append(
                issue(
                    "YouTube: metadados enganosos/spam",
                    "warning",
                    f"título em caixa alta: '{title}'",
                    "Use caixa normal; destaque no máximo uma palavra.",
                )
            )
    for n in range(1, 4):
        if not (out / f"thumb-{n}.png").exists():
            issues.append(issue("Pipeline", "blocker", f"out/thumb-{n}.png não existe", f"Rode lem thumbnails {slug}"))
            break
    return issues


# --------------------------------------------------------------------------- LLM


def render_prompt(phase: Phase, book: Book, script: Script, metadata: dict | None, previous: list) -> str:
    env = Environment(loader=FileSystemLoader(PROMPTS_DIR), undefined=StrictUndefined, autoescape=False)
    prev = [{"title": s.book.title, "angle": s.angle, "hook": s.scenes[0].narration} for _, s in previous]
    return env.get_template("conformidade.md.j2").render(
        phase=phase, book=book, script=script, metadata=metadata, previous=prev
    )


def run(slug: str, phase: Phase = "script", *, cfg: dict[str, Any] | None = None, llm=None) -> ComplianceReport:
    cfg = cfg or load_config()
    script = load_script(slug)
    book = load_book(slug) if book_path(slug).exists() else None
    previous = previous_scripts(slug)
    report = ComplianceReport(slug, phase)

    if phase == "script":
        report.issues += script_issues(book, script)
        report.issues += repetition_issues(script, previous)
        metadata = None
    else:
        report.issues += final_issues(slug, script, book, cfg)
        meta_path = project_dir(slug) / "out" / "metadata.json"
        metadata = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else None

    llm = llm or get_llm(cfg)
    review_book = book or Book(slug=slug, title=script.book.title, author=script.book.author)
    review = llm.review_compliance(render_prompt(phase, review_book, script, metadata, previous), slug=slug)
    if review is None:
        report.summary = "Revisão por IA não rodou (modo free): só checagens automáticas. Use /revisar-conformidade."
    else:
        report.llm_reviewed = True
        report.summary = review.summary
        report.issues += review.issues

    report.path = report_path(slug, phase)
    write_json(report.path, report.to_dict())
    return report
