"""Modelos de dados do pipeline (fonte da verdade dos schemas).

Qualquer mudança em Timeline* precisa ser espelhada em renderer/src/schema.ts
(o teste de contrato garante a sincronia).
"""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

SCHEMA_VERSION = "1.1"  # roteiro (script.json)
TIMELINE_SCHEMA_VERSION = "1.0"  # contrato com renderer/src/schema.ts
WORDS_PER_MINUTE = 150
# Duração dinâmica (SDD §6.1): o livro cai numa faixa de N a N+1 minutos, N = target_minutes (5 a 8).
MIN_TARGET_MINUTES, MAX_TARGET_MINUTES = 5, 8
# Faixa longa (10 a 12 min), só escolhida à mão no book.yaml: piloto de vídeos mais longos. A pesquisa
# automática continua escolhendo de 5 a 8.
MAX_MANUAL_TARGET_MINUTES = 11
MIDROLL_MINUTES = 8  # a partir de 8:00 o YouTube libera anúncios no meio do vídeo
MIN_WORDS, MAX_WORDS = MIN_TARGET_MINUTES * WORDS_PER_MINUTE, (MAX_TARGET_MINUTES + 1) * WORDS_PER_MINUTE
LEGACY_WORDS = (450, 750)  # roteiros schema 1.0 (vídeos de 3 a 5 min já publicados)
HOOK_MAX_WORDS, HOOK_FIRST_SENTENCE_MAX_WORDS = 40, 25
TITLE_HOOK_MAX_WORDS, THUMBNAIL_MAX_WORDS = 8, 4
MAX_QUOTES, MAX_QUOTE_WORDS = 2, 25
SHORT_MAX_SECONDS = 59


def count_words(text: str) -> int:
    return len(re.findall(r"\b[\wÀ-ÿ'-]+\b", text))


def sentences(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"(?<=[.!?])\s+", text.strip()) if p.strip()]


def word_budget(target_minutes: int) -> tuple[int, int]:
    """Palavras da narração para a faixa de `target_minutes` a `target_minutes + 1` minutos (150 palavras/min)."""
    return target_minutes * WORDS_PER_MINUTE, (target_minutes + 1) * WORDS_PER_MINUTE


# Figurino do personagem das thumbnails (lem/character.py), escolhido pelo tema do livro.
Outfit = Literal["casual", "treino", "terno", "estrategista", "filosofo", "cientista", "orador"]
OUTFIT_HELP = (
    "Figurino do personagem da thumbnail pelo tema: casual (geral), treino (hábitos, saúde, disciplina), terno "
    "(finanças, carreira, negócios, liderança), estrategista (estratégia, guerra, poder), filosofo (filosofia, "
    "estoicismo), cientista (psicologia, ciência, cérebro), orador (comunicação, oratória, persuasão)."
)

TargetMinutes = Field(
    None,
    ge=MIN_TARGET_MINUTES,
    le=MAX_MANUAL_TARGET_MINUTES,
    description="Faixa de duração do vídeo: N a N+1 minutos (5 = ágil, 8 = estendida com mid-roll; 9 a 11 só "
    "escolhidos à mão no book.yaml).",
)


# --------------------------------------------------------------------------- livro


ContentOrigin = Literal["human", "ai_draft"]
VideoFormat = Literal["missoes", "erros", "caso", "vale_a_pena"]
VIDEO_FORMAT_HELP = (
    "Formato do vídeo (lem/formats.py): missoes (cada ideia é uma missão), erros (os erros que o livro corrige), "
    "caso (uma história do livro do começo ao fim) ou vale_a_pena (análise crítica: para quem é e para quem não é)."
)
HEX_COLOR = r"^#[0-9A-Fa-f]{6}$"


class CoverPalette(BaseModel):
    """Cores dominantes da capa (edição brasileira) usadas como chamariz no vídeo, nos Shorts e na thumbnail."""

    background: str = Field(pattern=HEX_COLOR, description="Cor que ocupa a maior área da capa (#RRGGBB).")
    primary: str = Field(pattern=HEX_COLOR, description="Cor do título do livro na capa (#RRGGBB).")
    accent: str = Field(pattern=HEX_COLOR, description="Segunda cor de destaque da capa (#RRGGBB).")


class Book(BaseModel):
    slug: str
    title: str
    author: str = ""
    year: int | None = None
    category: str = "desenvolvimento pessoal"
    notes: str = Field("", description="Notas e ideias-chave do livro (do usuário ou rascunho pesquisado por IA).")
    personal_take: str = Field(
        "",
        description="Opinião do canal: o que vale, críticas, para quem é. Em ai_draft é uma análise crítica "
        "rascunhada por IA e revisada pelo usuário, nunca uma experiência pessoal inventada.",
    )
    affiliate_link: str | None = Field(None, description="Link amzn.to do Amazon Associados.")
    buy_link: str | None = Field(
        None, description="Link comum do livro na Amazon (sem afiliado): vai na descrição sem aviso de comissão."
    )
    cover_palette: CoverPalette | None = Field(
        None, description="Cores da capa: substituem as do tema no vídeo, nos Shorts e nas thumbnails."
    )
    cover_asin: str | None = Field(
        None, description="Código (ASIN) do livro na Amazon: de onde vem a imagem da capa (cores e miniatura)."
    )
    show_cover: bool | None = Field(
        None,
        description="Miniatura da capa no vídeo: true/false sobrescreve `video.cover_thumb.enabled` do "
        "config.yaml só para este livro; vazio segue o config.",
    )
    public_domain: bool = False
    content_origin: ContentOrigin = Field(
        "human",
        description="'human': notas/opinião escritas pelo usuário. 'ai_draft': geradas por IA a partir do nome "
        "do livro (exigem fontes e revisão humana na aprovação).",
    )
    sources: list[str] = Field(default_factory=list, description="URLs consultadas na pesquisa (ai_draft).")
    uncertainties: list[str] = Field(
        default_factory=list, description="Pontos que a pesquisa não confirmou; o roteiro deve evitá-los."
    )
    target_minutes: int | None = TargetMinutes
    angle_hint: str = Field(
        "", description="Estratégia editorial sugerida pela pesquisa (ângulo, tipo de abertura, o que evitar)."
    )
    outfit: Outfit | None = Field(None, description=OUTFIT_HELP + " Vazio: casual.")
    video_format: VideoFormat | None = Field(
        None, description=VIDEO_FORMAT_HELP + " Vazio: rodízio automático (o menos usado nos últimos vídeos)."
    )

    @property
    def minutes(self) -> int:
        """Faixa usada no roteiro (padrão: a ágil, 5 a 6 min)."""
        return self.target_minutes or MIN_TARGET_MINUTES

    def missing_for_script(self) -> list[str]:
        """O que falta no book.yaml para gerar o roteiro (lista vazia = pronto)."""
        missing: list[str] = []
        if not self.author.strip():
            missing.append("author")
        if not self.notes.strip():
            missing.append("notes")
        if not self.personal_take.strip():
            missing.append("personal_take")
        if self.content_origin == "ai_draft" and not self.sources:
            missing.append("sources (rascunho de IA precisa de pelo menos 1 fonte consultada)")
        return missing


class BookResearch(BaseModel):
    """Saída estruturada da pesquisa automática a partir do nome do livro (`lem research`)."""

    title: str = Field(description="Título como publicado no Brasil (ou o original, se não houver edição pt-BR).")
    author: str
    year: int | None = Field(None, description="Ano da primeira publicação original.")
    category: str
    public_domain: bool = False
    key_ideas: list[str] = Field(
        min_length=3, max_length=10, description="Ideias centrais, parafraseadas (nunca transcritas)."
    )
    critical_take: str = Field(
        description="Análise do canal em 2 a 4 frases: o que vale, uma crítica ou limitação real, para quem é. "
        "Sem fingir leitura ou experiência pessoal."
    )
    sources: list[str] = Field(min_length=1)
    uncertainties: list[str] = Field(default_factory=list)
    target_minutes: int = Field(
        ge=MIN_TARGET_MINUTES,
        le=MAX_TARGET_MINUTES,
        description="Faixa de duração: 5 (tese direta/aforístico) a 8 (bestseller denso, finanças, psicologia; "
        "libera mid-roll). O vídeo terá de N a N+1 minutos.",
    )
    cover_palette: CoverPalette | None = Field(
        None,
        description="Cores dominantes da capa da edição brasileira mais vendida, em #RRGGBB. Deixe vazio se "
        "não encontrou uma descrição ou imagem confiável da capa.",
    )
    angle_hint: str = Field(
        description="1 a 2 frases: ângulo editorial, tipo de abertura (dilema, cena no meio da história, custo de "
        "ignorar o problema) e o que evitar."
    )
    outfit: Outfit = Field(description=OUTFIT_HELP)

    @field_validator("key_ideas")
    @classmethod
    def _no_long_quotes(cls, v: list[str]) -> list[str]:
        for idea in v:
            if count_words(idea) > 40:
                raise ValueError("cada ideia-chave deve ter no máximo 40 palavras (parafraseie)")
        return v

    def apply_to(self, book: Book) -> Book:
        return book.model_copy(
            update={
                "title": self.title or book.title,
                "author": self.author,
                "year": self.year,
                "category": self.category,
                "public_domain": self.public_domain,
                "notes": "\n".join(f"- {i}" for i in self.key_ideas) + "\n",
                "personal_take": self.critical_take.strip() + "\n",
                "sources": self.sources,
                "uncertainties": self.uncertainties,
                "content_origin": "ai_draft",
                # faixa escolhida à mão no book.yaml tem prioridade sobre a da pesquisa
                "target_minutes": book.target_minutes or self.target_minutes,
                "angle_hint": self.angle_hint,
                # figurino escolhido à mão no book.yaml tem prioridade sobre o da pesquisa
                "outfit": book.outfit or self.outfit,
                # cores escolhidas à mão no book.yaml têm prioridade sobre as da pesquisa
                "cover_palette": book.cover_palette or self.cover_palette,
            }
        )


# --------------------------------------------------------------------------- roteiro


class SceneType(StrEnum):
    HOOK = "hook"
    CONTEXT = "context"
    IDEA = "idea"
    STORY = "story"
    QUIZ = "quiz"
    SELF_CHECK = "self_check"
    CHALLENGE = "challenge"
    RECAP = "recap"
    CTA = "cta"


VisualKind = Literal["icon", "illustration", "generated_image", "chart", "quote_card", "quiz_card", "checklist"]


class Visual(BaseModel):
    kind: VisualKind = "icon"
    query: str = Field("", description="2–4 palavras em inglês (ícone ou prompt de imagem).")
    layout: str = "center-burst"


class Quiz(BaseModel):
    question: str
    options: list[str] = Field(min_length=3, max_length=3)
    correct_index: int = Field(ge=0, le=2)
    reveal_narration: str


class Scene(BaseModel):
    id: str
    type: SceneType
    narration: str
    on_screen_text: str = ""
    emphasis_words: list[str] = Field(default_factory=list, max_length=3)
    visual: Visual = Field(default_factory=Visual)
    chapter: str | None = None
    quiz: Quiz | None = None
    checklist: list[str] | None = None
    quote: str | None = Field(None, description="Citação literal (≤ 25 palavras), se houver.")
    confidence: Literal["high", "low"] = "high"
    short_candidate: bool = False

    @field_validator("on_screen_text")
    @classmethod
    def _short_on_screen(cls, v: str) -> str:
        if count_words(v) > 7:
            raise ValueError("on_screen_text deve ter no máximo 7 palavras")
        return v

    @model_validator(mode="after")
    def _type_payload(self) -> Scene:
        if self.type == SceneType.QUIZ and self.quiz is None:
            raise ValueError(f"cena {self.id}: type=quiz exige o campo 'quiz'")
        if self.type == SceneType.SELF_CHECK and not self.checklist:
            raise ValueError(f"cena {self.id}: type=self_check exige 'checklist'")
        if self.quote and count_words(self.quote) > MAX_QUOTE_WORDS:
            raise ValueError(f"cena {self.id}: citação com mais de {MAX_QUOTE_WORDS} palavras")
        return self

    @property
    def spoken_text(self) -> str:
        extra = self.quiz.reveal_narration if self.quiz else ""
        return f"{self.narration} {extra}".strip()


class ShortSpec(BaseModel):
    """Short vertical derivado do vídeo principal (reaproveita o áudio das cenas)."""

    id: str
    title: str = Field(max_length=100)
    hook_narration: str = Field(description="Gancho próprio do Short, ≤ 15 palavras, sintetizado à parte.")
    hook_text: str = Field(
        "", description="Texto grande na tela durante o gancho (≤ 7 palavras). Vazio: o pipeline deriva do gancho."
    )
    cover_text: str = Field(
        "",
        description="Capa do Short (1º quadro e thumbnail no feed): 2 a 4 palavras de impacto, em tom de alerta ou "
        "segredo (ex.: 'Pare de confiar nele'). Vazio: o pipeline deriva do gancho ou usa o nome do livro.",
    )
    scene_ids: list[str] = Field(min_length=1, max_length=3)
    cta_narration: str = Field(
        "O vídeo completo está no canal.",
        description="Fecho do Short: aponta para o vídeo completo e termina numa frase que emenda no gancho (loop).",
    )

    @field_validator("hook_narration")
    @classmethod
    def _hook_len(cls, v: str) -> str:
        if count_words(v) > 15:
            raise ValueError("hook_narration do Short deve ter no máximo 15 palavras")
        return v

    @field_validator("hook_text")
    @classmethod
    def _hook_text_len(cls, v: str) -> str:
        if count_words(v) > 7:
            raise ValueError("hook_text do Short deve ter no máximo 7 palavras")
        return v

    @field_validator("cover_text")
    @classmethod
    def _cover_text_len(cls, v: str) -> str:
        if count_words(v) > 5:
            raise ValueError("cover_text do Short deve ter no máximo 5 palavras (ideal: 2 a 4)")
        return v


class BookRef(BaseModel):
    title: str
    author: str
    year: int | None = None


class Script(BaseModel):
    schema_version: str = SCHEMA_VERSION
    status: Literal["draft", "approved"] = "draft"
    approved_by: str | None = Field(
        None, description="Quem aprovou: 'human' (lem approve) ou 'auto:compliance' (revisão automática)."
    )
    book: BookRef
    angle: str
    title_hook: str = Field(
        "",
        description="Gancho do título, escrito ANTES do roteiro: resultado + condição que surpreende, 3 a 8 "
        "palavras. O título final é '<nome do livro>: <title_hook>' e o hook espelha essa promessa.",
    )
    theme_id: str = "warm-editorial"
    target_minutes: int | None = TargetMinutes
    target_duration_s: int = 270
    scenes: list[Scene]
    shorts: list[ShortSpec] = Field(default_factory=list, max_length=3)
    sources: list[str] = Field(default_factory=list)
    personal_take: str
    affiliate_link: str | None = None
    thumbnail_text: str = Field(
        "", max_length=40, description="Texto grande da thumbnail (2–4 palavras). Vazio: usa o on_screen_text do hook."
    )
    video_format: VideoFormat = Field("missoes", description=VIDEO_FORMAT_HELP)
    next_video: str = Field(
        "",
        description="Slug de um vídeo já publicado do canal que o cta indica como o próximo a assistir (da lista "
        "dada no prompt). Vazio quando não há vídeo publicado relacionado.",
    )

    @property
    def legacy(self) -> bool:
        """Roteiro do formato antigo (schema 1.0, 3 a 5 min), mantido válido para o histórico do canal."""
        return self.schema_version == "1.0"

    @property
    def word_range(self) -> tuple[int, int]:
        if self.legacy:
            return LEGACY_WORDS
        return word_budget(self.target_minutes or MIN_TARGET_MINUTES)

    # ---------------- regras editoriais (SDD §6) ----------------
    @model_validator(mode="after")
    def _structure(self) -> Script:
        errors: list[str] = []
        types = [s.type for s in self.scenes]
        ids = [s.id for s in self.scenes]

        if len(set(ids)) != len(ids):
            errors.append("ids de cena duplicados")
        if not types or types[0] != SceneType.HOOK:
            errors.append("a primeira cena deve ser 'hook'")
        else:
            hook = self.scenes[0].narration
            if count_words(hook) > HOOK_MAX_WORDS:
                errors.append(f"o hook deve ter no máximo {HOOK_MAX_WORDS} palavras (≈ 15 s)")
            first = sentences(hook)[:1]
            if not self.legacy and first and count_words(first[0]) > HOOK_FIRST_SENTENCE_MAX_WORDS:
                errors.append(
                    f"a 1ª frase do hook deve ter no máximo {HOOK_FIRST_SENTENCE_MAX_WORDS} palavras (quebra de padrão)"
                )
        n_ideas = types.count(SceneType.IDEA)
        if not 3 <= n_ideas <= 5:
            errors.append(f"são necessárias 3 a 5 cenas 'idea' (há {n_ideas})")
        if SceneType.QUIZ not in types:
            errors.append("é necessário pelo menos 1 'quiz'")
        if SceneType.SELF_CHECK not in types and SceneType.CHALLENGE not in types:
            errors.append("é necessário pelo menos 1 'self_check' ou 'challenge'")
        if SceneType.RECAP not in types or SceneType.CTA not in types:
            errors.append("o roteiro precisa de 'recap' e 'cta'")
        elif types.index(SceneType.RECAP) > types.index(SceneType.CTA):
            errors.append("'recap' deve vir antes do 'cta'")
        if not self.personal_take.strip():
            errors.append("personal_take é obrigatório (antídoto contra conteúdo repetitivo)")

        words = self.total_words
        lo, hi = self.word_range
        if not lo <= words <= hi:
            faixa = "" if self.legacy else f" para a faixa de {self.target_minutes or MIN_TARGET_MINUTES} min"
            errors.append(f"narração com {words} palavras; o intervalo{faixa} é {lo}–{hi}")
        if not self.legacy:
            if self.target_minutes is None:
                errors.append(f"target_minutes é obrigatório ({MIN_TARGET_MINUTES} a {MAX_MANUAL_TARGET_MINUTES})")
            if not self.title_hook.strip():
                errors.append("title_hook é obrigatório (gancho do título, escrito antes do roteiro)")
            elif count_words(self.title_hook) > TITLE_HOOK_MAX_WORDS:
                errors.append(f"title_hook deve ter no máximo {TITLE_HOOK_MAX_WORDS} palavras")
            if count_words(self.thumbnail_text) > THUMBNAIL_MAX_WORDS:
                errors.append(f"thumbnail_text deve ter no máximo {THUMBNAIL_MAX_WORDS} palavras")

        quotes = [s for s in self.scenes if s.quote]
        if len(quotes) > MAX_QUOTES:
            errors.append(f"no máximo {MAX_QUOTES} citações literais (há {len(quotes)})")

        for short in self.shorts:
            missing = set(short.scene_ids) - set(ids)
            if missing:
                errors.append(f"short {short.id} referencia cenas inexistentes: {sorted(missing)}")

        if errors:
            raise ValueError("Roteiro inválido:\n- " + "\n- ".join(errors))
        return self

    @property
    def total_words(self) -> int:
        return sum(count_words(s.spoken_text) for s in self.scenes)

    @property
    def estimated_duration_s(self) -> float:
        return self.total_words / WORDS_PER_MINUTE * 60

    def scene(self, scene_id: str) -> Scene:
        return next(s for s in self.scenes if s.id == scene_id)


class ScriptDraft(Script):
    """Schema enviado ao Claude (structured outputs) para gerar o roteiro.

    A API recusa schemas com mais de 24 campos opcionais ("Schema is too complex"). Aqui os campos que o
    modelo sempre deve escrever viram obrigatórios; o resultado é convertido em `Script`.
    """

    title_hook: str = Field(
        description="Gancho do título, escrito ANTES do roteiro: resultado + condição que surpreende, 3 a 8 "
        "palavras. O título final é '<nome do livro>: <title_hook>' e o hook espelha essa promessa."
    )
    target_minutes: int = Field(
        ge=MIN_TARGET_MINUTES,
        le=MAX_MANUAL_TARGET_MINUTES,
        description="Faixa de duração do vídeo: N a N+1 minutos (use a do livro).",
    )
    thumbnail_text: str = Field(max_length=40, description="Texto grande da thumbnail (2–4 palavras).")
    video_format: VideoFormat = Field(description="Formato pedido no prompt (seção 'Formato deste vídeo').")
    next_video: str = Field(
        description="Slug do vídeo já publicado que o cta indica (um da lista do prompt), ou vazio se não houver."
    )
    sources: list[str] = Field(description="URLs que sustentam o roteiro (as mesmas do book.yaml).")


# --------------------------------------------------------------------------- conformidade


class ComplianceIssue(BaseModel):
    policy: str = Field(description="Política afetada, ex.: 'YouTube: conteúdo inautêntico', 'Amazon Associados'.")
    severity: Literal["blocker", "warning"] = Field(
        description="blocker: risco real de violar a política (o vídeo não sai); warning: melhoria recomendada."
    )
    evidence: str = Field(description="Trecho ou campo exato que causou o problema.")
    fix: str = Field(description="Como corrigir, em uma frase acionável.")


class ComplianceReview(BaseModel):
    """Saída estruturada da revisão de conformidade feita pelo LLM (`lem compliance`)."""

    summary: str = Field(description="Parecer em 1 a 3 frases.")
    issues: list[ComplianceIssue] = Field(default_factory=list)


# --------------------------------------------------------------------------- metadados do YouTube

TITLE_MAX = 70  # o nome do livro abre o título; o YouTube corta perto de 70 na busca
TAGS_MAX_CHARS = 500  # limite do YouTube para a soma das tags


class CommunityPoll(BaseModel):
    question: str = Field(max_length=200)
    options: list[str] = Field(min_length=2, max_length=5)


class MainMetadataDraft(BaseModel):
    """Parte criativa dos metadados do vídeo principal (LLM ou Claude Code); o pipeline monta a descrição."""

    titles: list[str] = Field(
        min_length=3,
        max_length=3,
        description=(
            "3 títulos ≤ 70 caracteres, todos começando pelo nome do livro: promessa, autor + benefício, número/lista."
        ),
    )
    intro: str = Field(
        description="2 linhas de abertura da descrição: promessa do vídeo + título do livro e autor (palavra-chave)."
    )
    summary: str = Field(description="Resumo em 3 a 5 linhas, parafraseado, incluindo a opinião do canal.")
    tags: list[str] = Field(min_length=10, max_length=15, description="10 a 15 tags em PT-BR, sem '#'.")
    hashtags: list[str] = Field(default_factory=list, max_length=3, description="Até 3 hashtags, com '#'.")
    pinned_comment: str = Field(
        description="Comentário fixado: a mesma pergunta que divide opiniões (debate_question / CTA do vídeo)."
    )
    community_poll: CommunityPoll
    debate_question: str = Field(
        "",
        max_length=160,
        description=(
            "Pergunta que divide opiniões, com dois lados defensáveis, ex.: 'Sun Tzu está certo: vale mais evitar"
            " a briga do que vencê-la? Ou isso é covardia?'. Vai no fim do resumo da descrição."
        ),
    )

    @field_validator("titles")
    @classmethod
    def _titles_len(cls, v: list[str]) -> list[str]:
        long = [t for t in v if len(t) > TITLE_MAX]
        if long:
            raise ValueError(f"títulos com mais de {TITLE_MAX} caracteres: {long}")
        return v

    @field_validator("tags")
    @classmethod
    def _tags_total(cls, v: list[str]) -> list[str]:
        v = [t.lstrip("#").strip() for t in v]
        if sum(len(t) for t in v) > TAGS_MAX_CHARS:
            raise ValueError(f"as tags somam mais de {TAGS_MAX_CHARS} caracteres")
        return v

    @field_validator("hashtags")
    @classmethod
    def _hash(cls, v: list[str]) -> list[str]:
        return [h if h.startswith("#") else f"#{h}" for h in (x.strip().replace(" ", "") for x in v)]


class ShortMetadataDraft(BaseModel):
    id: str
    title: str = Field(
        max_length=100, description="Título do Short começando pelo nome do livro e terminando em #shorts."
    )
    description: str = Field(description="1 a 2 linhas que funcionam sozinhas e apontam para o vídeo completo.")
    question: str = Field(
        "",
        max_length=160,
        description="Pergunta que divide opiniões sobre o gancho do Short, para puxar comentários.",
    )


class CarouselLesson(BaseModel):
    title: str = Field(max_length=60, description="A lição em 3 a 7 palavras (vira o título do slide).")
    text: str = Field(max_length=220, description="1 a 2 frases práticas, parafraseadas, que funcionam sozinhas.")


class InstagramDraft(BaseModel):
    """Textos do Instagram (Reels, carrossel e Story), gerados junto com os metadados do YouTube."""

    carousel_title: str = Field(
        max_length=60, description="Capa do carrossel, ex.: '5 lições de Hábitos Atômicos' (sem o subtítulo)."
    )
    lessons: list[CarouselLesson] = Field(
        min_length=3, max_length=5, description="3 a 5 lições do vídeo, uma por slide, na ordem do vídeo."
    )
    carousel_caption: str = Field(
        description="Legenda do carrossel: 2 a 4 linhas, convite para salvar e uma pergunta para os comentários."
    )
    reel_caption: str = Field(description="1 a 2 linhas que abrem a legenda dos Reels e convidam para o vídeo.")
    story_text: str = Field(max_length=40, description="Texto curto do Story do vídeo novo, ex.: 'Vídeo novo!'.")
    hashtags: list[str] = Field(
        min_length=5, max_length=12, description="5 a 12 hashtags em PT-BR, com '#', do nicho de livros e do tema."
    )

    @field_validator("hashtags")
    @classmethod
    def _hash(cls, v: list[str]) -> list[str]:
        return [h if h.startswith("#") else f"#{h}" for h in (x.strip().replace(" ", "") for x in v) if h]


class MetadataDraft(BaseModel):
    main: MainMetadataDraft
    shorts: list[ShortMetadataDraft] = Field(default_factory=list)
    instagram: InstagramDraft | None = Field(
        None, description="Textos do Instagram (carrossel, Reels e Story). Sempre preencha."
    )


# --------------------------------------------------------------------------- timeline (contrato com o renderer)


class TimelineWord(BaseModel):
    text: str
    start_frame: int
    end_frame: int


class TimelineScene(BaseModel):
    id: str
    type: SceneType
    start_frame: int
    duration_frames: int
    audio_src: str | None = None
    on_screen_text: str = ""
    emphasis_words: list[str] = Field(default_factory=list)
    visual: Visual
    layout_variant: int = 0
    asset_src: str | None = None
    quiz: Quiz | None = None
    checklist: list[str] | None = None
    words: list[TimelineWord] = Field(default_factory=list)


class Theme(BaseModel):
    id: str
    name: str
    background: str
    surface: str
    primary: str
    accent: str
    text: str
    font_heading: str
    font_body: str
    icon_style: str = "line"


class CoverOverlay(BaseModel):
    """Miniatura da capa num canto da tela, por pouco tempo (referência de resenha; nunca fundo nem arte principal)."""

    src: str = Field(description="Imagem dentro de renderer/public (projects/<slug>/images/cover.jpg).")
    windows: list[tuple[int, int]] = Field(
        default_factory=list, description="Janelas (start_frame, duration_frames) em que a miniatura aparece."
    )


class ShortCover(BaseModel):
    """Capa do Short: tela cheia no 1º quadro (durante o gancho) e a mesma imagem vai como thumbnail do Short."""

    text: str = Field(description="2 a 4 palavras grandes, em caixa alta; a última fica na cor de destaque.")
    book: str = Field(description="Nome curto do livro (+ autor), numa faixa menor abaixo do texto.")
    accent: str = Field(description="Cor de destaque legível no fundo navy.")
    character_src: str | None = Field(None, description="Personagem do canal dentro de renderer/public, se houver.")
    duration_frames: int = Field(gt=0, description="Quantos quadros a capa fica na tela a partir do quadro 0.")


class Timeline(BaseModel):
    schema_version: str = TIMELINE_SCHEMA_VERSION
    format: Literal["main", "short"] = "main"
    fps: int = 30
    width: int
    height: int
    duration_frames: int
    title: str
    theme: Theme
    music_src: str | None = None
    ducking_db: float = -20
    chapters: list[tuple[int, str]] = Field(default_factory=list)
    scenes: list[TimelineScene]
    cover: CoverOverlay | None = None
    short_cover: ShortCover | None = None
