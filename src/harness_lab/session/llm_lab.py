"""The « LLM nu » screen (story 29): its texts (`content/llm_lab.yaml`, AD-19) and the pure
functions the session builds its events with (AD-1: the page counts nothing).

Everything here runs without an engine: token rows from ids and pieces, a model's dimensions
from a GGUF header or an engine's answer, and their French figures.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from functools import cache
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from harness_lab import config
from harness_lab.messages import join, msg, number, render
from harness_lab.models import gguf_meta
from harness_lab.models.candidates import piece_text
from harness_lab.models.gguf_meta import dimensions_from_header, positive_size

# Shared with the models layer: the servers' sizes, the candidates' texts.
__all__ = ["dimensions_from_header", "piece_text"]

TOKEN_LIMIT = 512  # the chips shown at most: the page stays fluid on a projector
TEXT_LIMIT = 2000  # the characters of a prompt the screen accepts
COMPARE_TOKENS = 40  # S6: each text of the witness's A/B at most
STEP_LIMIT = 64  # lot 6: the tokens the OUTPUT may add to the INPUT, one step at a time

# The dimensions a model's diagram shows, in its order.
DIMENSION_KEYS = ("vocab_size", "embedding_length", "layer_count", "head_count", "context_length")


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PluralText(_Strict):
    """A count-bearing text (correctif nuit du 2026-10-01, restes différés) : `one` for a
    singular count (`Intl.PluralRules`: 0 and 1 in French, 1 only in English and German),
    `other` otherwise, chosen by `llm.js`'s `text()` the way `i18n.js`'s `t()` already does
    for `content/ui.yaml`."""

    one: str
    other: str


class LabSection(_Strict):
    title_text: str
    intro_text: str
    # Story 5 of 2026-09-30: « Les questions que vous vous posez », the section answering them.
    questions_text: list[str]
    # F4 (L-01): one short answer (two or three sentences) per question, in the same order.
    answers_text: list[str]

    @model_validator(mode="after")
    def _one_answer_per_question(self) -> LabSection:
        if len(self.answers_text) != len(self.questions_text):
            raise ValueError("answers_text must have one answer per question")
        return self


class LabSections(_Strict):
    tokenization: LabSection
    sampling: LabSection
    loading: LabSection
    reading: LabSection
    generation: LabSection
    reasoning: LabSection


class TokenizationText(_Strict):
    prompt_label_text: str
    placeholder_text: str
    default_text_text: str
    # S5: the texts offered in one click, the counter under the field (`{n}`, `{max}`), what is
    # said once the text is cut, and while the witness loads or is missing.
    examples_label_text: str
    example_texts: list[str] = Field(min_length=1)
    counter_text: str
    ready_text: str  # `{tokens}`
    ready_link_text: str
    loading_witness_text: str
    witness_missing_text: str
    button_text: str
    running_text: str
    # Correctif nuit du 2026-10-01 (restes différés) : `token_noun` and `character_noun` are
    # the plural noun phrases `counts_text` and `estimate_text` compose from (`{n}` tokens
    # or characters); `more_text` is a lone count, so it is plural on its own.
    token_noun: PluralText
    character_noun: PluralText
    counts_text: str
    more_text: PluralText
    special_text: str
    special_help_text: str
    blanks_text: str
    exact_text: str
    empty_text: str


class DiagramSteps(_Strict):
    text_text: str
    tokens_text: str
    ids_text: str
    table_text: str
    table_caption_text: str
    params_text: str
    vector_text: str
    vector_caption_text: str
    layers_text: str
    layers_caption_text: str
    layers_only_caption_text: str


class VectorizationText(_Strict):
    title_text: str
    help_text: str
    unknown_text: str
    steps: DiagramSteps


class SamplingSetting(_Strict):
    label_text: str
    help_text: str


class SamplingSettings(_Strict):
    temperature: SamplingSetting
    top_k: SamplingSetting
    top_p: SamplingSetting
    min_p: SamplingSetting


class SamplingText(_Strict):
    reset_text: str
    start_text: str  # U9: the settings « Réinitialiser les réglages » gives back
    view_label_text: str  # F4: the settings' display, « Essentiel » / « Complet »
    view_essential_text: str
    view_full_text: str
    view_essential_note_text: str
    settings: SamplingSettings


class ReadingText(_Strict):
    empty_text: str
    send_text: str
    send_note_text: str
    rendered_label_text: str
    body_label_text: str
    # S7: part B's own text (the Input's until changed), why it cannot be sent, the answer.
    prompt_label_text: str
    follow_text: str
    own_text: str
    restore_text: str
    empty_field_text: str
    too_long_text: str
    answer_title_text: str
    no_answer_text: str
    token_noun: PluralText  # correctif nuit du 2026-10-01 : `tokens_text` composes two of these
    tokens_text: str
    waiting_text: str
    first_token_text: str
    read_rate_label_text: str
    output_rate_label_text: str
    rate_value_text: str
    stopped_column_text: str
    failed_column_text: str
    sampling_text: str


class GenerationStatus(_Strict):
    completed: str
    cancelled: str
    limit: str
    error: str


class GenerationText(_Strict):
    button_text: str
    stop_text: str
    running_text: str
    empty_text: str
    count_text: PluralText  # correctif nuit du 2026-10-01 : « 1 tokens produits »
    fragments_text: PluralText
    cloud_text: str
    server_text: str
    more_text: str
    # Story 16.2 (retours du 27/10, CAP-6): the colours' legend, the collapsible echo of the
    # prompt sent (étape 5 already shows it; its own summary).
    legend_text: str
    status: GenerationStatus


class LoadingStatus(_Strict):
    ok: str
    restored: str
    cancelled: str
    error: str


class LoadingBlock(_Strict):
    name_text: str
    sub_text: str


class LoadingBlocks(_Strict):
    """S7: the four blocks of a file's load, in order."""

    read: LoadingBlock
    place: LoadingBlock
    context: LoadingBlock
    ready: LoadingBlock


class LoadingText(_Strict):
    blocks: LoadingBlocks
    total_time_text: str
    unmeasured_text: str
    together_text: str
    together_note_text: str
    detail_text: str
    empty_text: str
    running_text: str
    total_text: str
    local_text: str
    status: LoadingStatus


class ReasoningText(_Strict):
    button_text: str
    same_text: str
    refused_text: str
    without_text: str
    with_text: str
    question_text: str
    not_asked_text: str
    despite_text: str
    none_received_text: str
    waiting_text: str
    not_run_text: str
    no_answer_text: str
    thinking_tokens_text: str
    answer_tokens_text: str
    stopped_column_text: str
    failed_column_text: str
    not_run_column_text: str
    none_text: str
    running_text: str
    first_done_text: str
    first_failed_text: str
    done_text: str
    empty_text: str
    stopped_text: str
    failed_text: str
    sampling_differs_text: str
    always_text: str
    unavailable_text: str
    # An answer empty or cut because of the reflection, said in parts B and C.
    thought_title_text: str
    no_room_text: str
    no_room_hidden_text: str
    cut_answer_text: str
    thought_only_text: str
    thinking_text: str
    answer_text: str
    count_text: PluralText  # correctif nuit du 2026-10-01
    fragments_count_text: PluralText
    reserve_text: PluralText


class CandidatesText(_Strict):
    title_text: str
    probability_text: str
    chance_text: str
    dropped_text: str
    chosen_text: str
    legend_text: str


class DistributionText(_Strict):
    """Story 5 of 2026-09-30: section 2's live distribution."""

    title_text: str
    intro_text: str
    empty_text: str
    probability_text: str
    chance_text: str
    dropped_text: str
    kept_text: str
    more_text: PluralText  # F4: « 1 autre candidat »
    tail_text: str
    tail_help_text: str


class CompareText(_Strict):
    """S6: stage 4, the same text continued by the witness with settings A and B."""

    subtitle_text: str
    tag_text: str
    example_tag_text: str
    example_note_text: str
    missing_text: str
    head_text: str
    example_head_text: str
    no_prompt_text: str
    lane_a_text: str
    lane_b_text: str
    shared_text: str
    essential_text: str
    same_text: str
    read_text: str
    hover_text: str
    running_text: str
    waiting_text: str
    empty_text: str
    end_text: str
    limit_text: str
    twice_zero_button_text: str
    twice_zero_intro_text: str
    twice_zero_running_text: str
    twice_zero_verdict_label_text: str


class StructuredText(_Strict):
    """G5 (E-02, I-13): the structured-output demonstration."""

    g5_imposed_title_text: str  # U11: first block, the schema and its grammar
    g5_answers_title_text: str  # U11: second block, the two answers
    g5_intro_text: str
    g5_prompt_label_text: str
    g5_prompt_text: str  # the request, the same twice
    g5_button_text: str
    g5_running_text: str
    g5_free_title_text: str
    g5_constrained_title_text: str
    g5_schema_title_text: str
    g5_grammar_title_text: str
    g5_valid_text: str
    g5_not_json_text: str
    g5_invalid_text: str  # JSON, but fields absent or of another type: {details}
    g5_missing_text: str  # {fields}
    g5_wrong_type_text: str  # {fields}
    g5_extra_text: str  # {fields}, the fields the schema does not list
    g5_empty_text: str
    g5_error_text: str
    g5_stopped_text: str
    # U11: the state of one answer, under its title.
    g5_waiting_text: str
    g5_writing_text: str
    g5_limit_text: str  # {count}
    g5_answer_stopped_text: str
    g5_answer_failed_text: str
    g5_not_started_text: str


class WindowText(_Strict):
    """Story 5 of 2026-09-30: section B's diagram of the context window."""

    title_text: str
    prompt_text: str
    free_text: str
    reserve_text: str
    output_text: PluralText  # correctif nuit du 2026-10-01 : « Réponse : 1 tokens »
    output_fragments_text: PluralText  # a server or a cloud model: fragments, not tokens
    caption_text: str


# ---------- lot 6 of 2026-10-04: the model's loop in three stages ----------


class StageStep(_Strict):
    """One step of a stage's stepper: its caption's title and text."""

    title_text: str
    text_text: str


class InputRows(_Strict):
    text_text: str
    tokens_text: str
    ids_text: str


class InputSteps(_Strict):
    text: StageStep
    tokens: StageStep
    ids: StageStep


class InputStage(_Strict):
    """1 INPUT: the text, its tokens, their ids, in aligned columns (real)."""

    title_text: str
    subtitle_text: str
    tag_text: str
    link_text: str  # the line down to the TRANSFORMATION
    rows: InputRows
    steps: InputSteps
    ids_count_text: PluralText  # « 5 nombres entre 0 et 248 319 »
    ids_unknown_text: PluralText  # the vocabulary's size unknown
    added_text: PluralText  # « dont 1 ajouté par l'OUTPUT », the session's figures unchanged
    column_label_text: str  # a column's accessible name
    produced_label_text: str  # the same, for a token the engine drew and the trainer added
    bos_text: str  # « Avant ces tokens, le moteur lit aussi {bos} » (the step's BOS)
    # Correction C of 2026-10-05: the example shown before any cut, its badge and what it is.
    example_tag_text: str  # the badge, in place of `tag_text`
    example_text: str
    # S5: the witness's cut of the default text, recorded in advance.
    example_tokens: list[str]
    example_ids: list[int]

    @model_validator(mode="after")
    def _ids_match_tokens(self) -> InputStage:
        if not self.example_tokens:
            raise ValueError("example_tokens: at least one token, the INPUT shows them")
        if len(self.example_ids) != len(self.example_tokens):
            raise ValueError("example_ids: one id per token of example_tokens")
        if any(i < 0 for i in self.example_ids):
            raise ValueError("example_ids: non-negative ids only")
        return self


class TransfoSheets(StageStep):
    """S9, step 1: each token has a vector, and close words have vectors that look alike."""

    name_text: str
    alone_text: str  # U14: why the last word is not enough, an example by hand
    choose_text: str
    question_text: str
    scale_text: str
    start_text: str
    read_text: str
    need_text: str


class TransfoLook(StageStep):
    """Step 2, attention: the last token's vector takes from the words before it."""

    name_text: str
    order_text: str  # U14: the same words in another order
    added_text: str
    addition_text: str
    before_text: str
    after_text: str
    change_text: str
    note_text: str  # the first token left out, the last one's look at itself not drawn
    trial_text: str  # Z8: the readings on the way are ours, the model reads at the end only


class TransfoCompute(StageStep):
    """Step 3: the vector completed from what it already holds."""

    name_text: str
    added_text: str
    before_text: str
    after_text: str
    changed_text: str  # the computation puts the answer first
    kept_text: str  # it was first already
    try_text: str
    not_final_text: str  # the answer stays first at the end
    not_final_behind_text: str  # Z8: another token is first at the end
    learned_text: str


class TransfoPhases(_Strict):
    """The spans of layers of `llm_transformation.phases`, by their key."""

    start_text: str
    words_text: str
    cities_text: str
    answer_text: str


class TransfoLayers(StageStep):
    """Step 4: the same vector, layer after layer, read after the one chosen."""

    name_text: str
    choose_text: str
    read_text: str
    one_text: str
    pair_text: str
    range_text: str
    phases: TransfoPhases


class TransfoHide(StageStep):
    """U8: an experiment outside the numbered steps, the country or « ville » hidden in one
    layer at a time; the model does nothing of the kind when it answers."""

    name_text: str
    next_text: str  # its name in « Suivant : … »
    choose_text: str
    button_text: str
    headline_text: str
    bar_text: str
    nothing_text: str
    hidden_text: str
    country_effect_text: str
    city_effect_text: str
    note_text: str


class TransfoFilmGroups(_Strict):
    """The bars of the film named by the page; the other groups bear the model's word."""

    city_text: str


class TransfoFilm(StageStep):
    """Step 5 (S10): every gesture of every layer, played one after the other."""

    name_text: str
    play_text: str
    pause_text: str
    again_text: str
    previous_text: str
    next_text: str
    position_text: str
    speed_text: str
    slow_text: str
    normal_text: str
    fast_text: str
    legend_text: str
    slowed_text: str  # U8: over the drawing while the film is slowed
    slow_cities_text: str
    slow_decisive_text: str
    reading_text: str
    others_text: str
    others_named_text: str  # a token outside the bars is the likeliest: it is named
    lead_text: str
    start_text: str
    start_effect_text: str
    look_text: str
    look_effect_text: str  # the first token takes the largest share
    look_effect_other_text: str  # Z8: it does not
    decisive_text: str
    compute_text: str
    compute_effect_text: str
    cities_text: str
    end_text: str
    end_effect_text: str
    end_drop_text: str  # Z8: the last computation lowered the answer
    note_text: str
    groups: TransfoFilmGroups


class TransfoSteps(_Strict):
    sheets: TransfoSheets
    look: TransfoLook
    compute: TransfoCompute
    layers: TransfoLayers
    hide: TransfoHide
    film: TransfoFilm


class TransfoName(_Strict):
    screen_text: str
    name_text: str


class TransfoFact(_Strict):
    """A sentence of « Pour aller plus loin » and the source it was checked in."""

    fact_text: str
    link_text: str
    url: str = Field(pattern=r"^https://")


class TransfoFacts(_Strict):
    title_text: str
    facts: list[TransfoFact] = Field(min_length=1)


class TransfoMore(_Strict):
    """S10, folded under the steps: the names the steps leave out, and their origin."""

    summary_text: str
    new_tab_text: str
    names_title_text: str
    names: list[TransfoName] = Field(min_length=1)
    blocks: list[TransfoFacts] = Field(min_length=1)


class TransfoPhrase(_Strict):
    """A recorded sentence (in French in every language) in the reader's words."""

    country_text: str
    translation_text: str  # the sentence itself in French: the page then shows no translation


class TransfoPhrases(_Strict):
    france: TransfoPhrase
    italy: TransfoPhrase
    spain: TransfoPhrase


class TransfoMine(_Strict):
    """S11: the learner's own text, read on this PC, in « Répétition » and « Le film »."""

    tag_text: str
    source_text: str
    # S24: a larger model, named in place of the witness.
    tag_model_text: str
    source_model_text: str
    models_label_text: str
    model_text: str  # the folded list's line
    running_model_text: str
    loading_model_text: str  # its first reading: the file checked, then loaded
    back_text: str
    try_text: str
    mine_text: str
    checking_text: str
    running_text: str
    stop_text: str
    empty_text: str
    changed_text: str
    again_text: str
    drawn_text: str
    head_text: str
    settled_text: str
    last_only_text: str
    changes_text: PluralText
    note_text: str
    no_arc_text: str


class TransfoStage(_Strict):
    """2 TRANSFORMATION (S9, S10): five steps and an experiment on the witness model's measures
    (`content/llm_transformation.json`), whose words and figures the page fills in."""

    title_text: str
    subtitle_text: str
    tag_text: str
    link_text: str  # the line down to the OUTPUT
    source_text: str  # where the values come from: measured in advance, nothing live
    other_text_text: str  # the INPUT's text is not this stage's sentence
    unavailable_text: str
    walk_label_text: str
    country_label_text: str
    prev_text: str
    next_text: str
    restart_text: str
    phrase_label_text: str
    sheet_title_text: str
    sheet_label_text: str
    before_text: str
    after_text: str
    word_text: str  # a word of a reading: « Londres (London) »
    sheet_word_text: str  # a word whose vector is compared: « dog (chien) »
    no_space_text: str
    blank_text: str  # a token of blanks or zero-width characters only
    broken_text: str  # a token that cuts a character in two
    city_word_text: str
    added_text: str  # the readings between the layers are added for the page
    fragments_text: str
    phrases: TransfoPhrases
    words: dict[str, str]  # the model's words, by the token without its spaces
    mine: TransfoMine
    steps: TransfoSteps
    more: TransfoMore


class ExampleCandidate(_Strict):
    """One word of the OUTPUT's example and its probability (S5: recorded in advance in the
    witness model, never read live)."""

    text: str
    p: float = Field(gt=0.0, le=1.0)


class OutputExample(_Strict):
    """Correction C of 2026-10-05: the OUTPUT's example, the six most probable words after
    the example's tokens and the rest of the vocabulary's mass; the session draws it again
    for any sampling (`candidates.distribution`, AD-1), the page only lays it out."""

    tag_text: str  # the badge, in place of `tag_text`
    note_text: str  # before the reason the real candidates cannot be read, or what to do
    # Correction F of 2026-10-05: the token drawn in the example, its chip's mention and
    # accessible name (`{texte}`: the token's text).
    drawn_text: str
    chip_label_text: str
    candidates: list[ExampleCandidate]
    tail: float = Field(ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _a_distribution(self) -> OutputExample:
        values = [c.p for c in self.candidates]
        if len(values) != 6:
            raise ValueError("candidates: six words, as the charts show")
        if values != sorted(values, reverse=True):
            raise ValueError("candidates: the most probable first")
        if abs(sum(values) + self.tail - 1.0) > 0.01:
            raise ValueError("candidates and tail: their probabilities add up to 1")
        return self


class OutputSteps(_Strict):
    logits: StageStep
    draw: StageStep
    token: StageStep


class OutputStage(_Strict):
    """3 OUTPUT: logits, the draw and its settings, the token the engine drew (real)."""

    title_text: str
    subtitle_text: str
    tag_text: str
    steps: OutputSteps
    sofar_label_text: str  # U9: the text « Tirer » extends
    sofar_last_text: str
    logits_title_text: str
    logits_text: str
    logits_start_text: str
    arrow_logits_text: str
    draw_title_text: str
    draw_text: str
    dropped_text: str  # « écarté ({reglage}) »
    kept_text: PluralText
    arrow_draw_text: str
    token_title_text: str
    draw_button_text: str
    append_text: str
    undo_text: str
    none_text: str
    history_text: str
    running_text: str
    # Correction E of 2026-10-05: the first load's read, the next token's candidates only.
    reading_text: str
    end_text: str
    raw_text: str  # the step reads the text without the chat template, unlike « Générer »
    limit_text: str
    step_token_text: str
    help_text: str  # the « ? » of a setting's name, for screen readers
    tokenize_first_text: str  # « Tirer » waits for the tokens of the text typed
    example: OutputExample  # correction C of 2026-10-05


class StagesText(_Strict):
    show_all_text: str  # the stepper's right button for INPUT and TRANSFORMATION
    input: InputStage
    transfo: TransfoStage
    output: OutputStage


class PrimerStep(_Strict):
    """F7: one step of the optional primer, in the three blocks of the scenarios' briefs (E3)."""

    title_text: str
    minutes: int = Field(gt=0)
    see_text: str
    do_text: str
    remember_text: str


class PrimerText(_Strict):
    """F7 (decision 6 c): the optional « Qu'est-ce qu'un LLM ? » path through this screen, out of
    the programme's duration. A content only: the steps order the screen's own parts."""

    summary_text: str
    intro_text: str
    essential_text: str
    see_label_text: str
    do_label_text: str
    remember_label_text: str
    duration_text: str
    steps: list[PrimerStep] = Field(min_length=1)


class LabContent(_Strict):
    title_text: str
    intro_text: str
    change_model_text: str
    active_model_text: str
    no_model_text: str
    busy_text: str
    sections: LabSections
    stages: StagesText  # lot 6 of 2026-10-04
    tokenization: TokenizationText
    vectorization: VectorizationText
    sampling: SamplingText  # story 29, increment 2
    reading: ReadingText
    generation: GenerationText
    loading: LoadingText  # story 29, increment 3
    reasoning: ReasoningText
    candidates: CandidatesText  # story 29, increment 4
    distribution: DistributionText  # story 5 of 2026-09-30
    compare: CompareText
    window: WindowText
    structured: StructuredText  # G5
    primer: PrimerText  # F7


@cache
def _read_lab_content(path: str, mtime_ns: int) -> LabContent:
    return LabContent.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))


def load_lab_content(lang: str = config.DEFAULT_LANGUAGE) -> LabContent:
    """Read `content/llm_lab.yaml` in `lang` (languages 4/5: the session's, never
    `settings.json`'s), again once the file changed (its modification time): a corrected
    file shows on the page's reload. Raises on an invalid file (the session traces it)."""
    path = config.content_file("llm_lab.yaml", lang)
    return _read_lab_content(str(path), path.stat().st_mtime_ns)


load_lab_content.cache_clear = _read_lab_content.cache_clear  # type: ignore[attr-defined]


def fr_int(n: int) -> str:
    """« 151 936 »: French thousands separator (narrow no-break space)."""
    return f"{n:,}".replace(",", " ")


def fr_count(n: int) -> str:
    """A large count in words: « 311 millions », « 1,2 milliard », else `fr_int`."""
    return count_text(n, config.DEFAULT_LANGUAGE)


# ---------- figures in the session's language (languages 5/5) ----------


def _french(lang: str) -> bool:
    return config.as_language(lang) == config.DEFAULT_LANGUAGE


def lang_int(n: int, lang: str) -> str:
    """`fr_int` in `lang`: « 151 936 », « 151,936 », « 151.936 »."""
    return fr_int(n) if _french(lang) else number(n, lang)


def count_text(n: int, lang: str) -> str:
    """`fr_count` in `lang`: « 1,2 milliard », « 1.2 billion », « 1,2 Milliarden »."""
    for size, word in ((10**9, "billion"), (10**6, "million")):
        value = n / size
        # The unit and the plural from the rounded value: never « 1000 millions ».
        rounded = round(value, 1) if value < 10 else float(round(value))
        if rounded >= 1 and (size == 10**9 or rounded < 1000):
            text = f"{rounded:.1f}".rstrip("0").rstrip(".")
            if _french(lang):
                text = text.replace(".", ",")
            else:
                text = number(rounded, lang, 1 if "." in text else 0)
            return msg(f"llm_lab.count.{word}", lang, count=rounded, n=text)
    return lang_int(n, lang)


# ---------- tokens ----------


def token_rows(
    ids: Sequence[int],
    pieces: Sequence[bytes],
    specials: Iterable[str],
    limit: int = TOKEN_LIMIT,
) -> tuple[list[dict[str, Any]], int]:
    """The chips of the first `limit` tokens, `{id, text, special}`, and how many more there
    are. `pieces`: the bytes of those tokens (at least the first `limit`); `specials`: the
    vocabulary's special tokens (template markers), each read as one token."""
    special = set(specials)
    rows = []
    for token, piece in zip(ids[:limit], pieces[:limit], strict=False):
        text = piece_text(piece)
        rows.append({"id": int(token), "text": text, "special": text in special})
    return rows, max(len(ids) - limit, 0)


# ---------- dimensions ----------


def merge_dimensions(*sources: dict[str, Any] | None) -> dict[str, int | None]:
    """The first known value of each dimension, in the order of `sources`."""
    merged: dict[str, int | None] = dict.fromkeys(DIMENSION_KEYS)
    for source in sources:
        for name in DIMENSION_KEYS:
            if merged[name] is None and source:
                merged[name] = positive_size(source.get(name))
    return merged


def dimensions_payload(
    dims: dict[str, Any] | None,
    source_text: str,
    *,
    lang: str = config.DEFAULT_LANGUAGE,
    architecture: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """`llm_tokenized.dimensions`: the values (`None` when unknown), the embedding table's
    size (vocabulary × dimension), their figures in `lang`, and where they come from (a
    `Message` rendered in `lang`), with what is unknown. Lot 6 of 2026-10-04: the largest
    id (`figures_text.max_id`, the INPUT's « entre 0 et … ») and `architecture` (D4,
    `architecture_from_header`'s), `None` when not given."""
    values = {name: positive_size((dims or {}).get(name)) for name in DIMENSION_KEYS}
    vocab, width = values["vocab_size"], values["embedding_length"]
    params = vocab * width if vocab and width else None
    figures = {name: lang_int(v, lang) if v else None for name, v in values.items()}
    figures["embedding_params"] = count_text(params, lang) if params else None
    figures["max_id"] = lang_int(vocab - 1, lang) if vocab else None
    source_text = render(source_text, lang)
    missing = [msg(f"llm_lab.dimension.{n}", lang) for n in DIMENSION_KEYS if values[n] is None]
    if missing:
        source_text = msg("llm_lab.unknown", lang, source=source_text, names=join(missing, lang))
    return values | {
        "embedding_params": params,
        "figures_text": figures,
        "source_text": source_text,
        "architecture": architecture,
    }


# ---------- lot 6 of 2026-10-04 (D4): the model's family, from its GGUF header ----------

# Architectures llama.cpp runs with recurrent (or convolution) layers among the attention ones.
HYBRID_ARCHITECTURES = frozenset(
    {
        "mamba",
        "mamba2",
        "rwkv6",
        "rwkv7",
        "jamba",
        "falcon-h1",
        "granitehybrid",
        "lfm2",
        "nemotron_h",
        "plamo2",
    }
)
# `{arch}.{prefix}…` keys only a recurrent (or short convolution) layer has.
HYBRID_KEY_PREFIXES = ("ssm.", "shortconv.", "wkv.")
ARCHITECTURE_FIGURES = (
    "attention_interval",
    "kv_head_count",
    "feed_forward_length",
    "expert_count",
    "expert_used_count",
)


def _regular_interval(kv_heads: list[Any]) -> int | None:
    """The period of the full-attention layers when a per-layer `head_count_kv` (0: a
    recurrent layer) puts them exactly every n layers, the last of each n; else `None`."""
    attends = [isinstance(v, int | float) and not isinstance(v, bool) and v > 0 for v in kv_heads]
    if not any(attends) or all(attends):
        return None
    period = attends.index(True) + 1
    regular = all(a == ((i + 1) % period == 0) for i, a in enumerate(attends))
    return period if regular else None


def classify_header(meta: dict[str, Any] | None) -> dict[str, Any]:
    """The family of a GGUF header (`gguf_meta.read_metadata`), its values only. Hybrid
    when `{arch}.ssm.*`, `{arch}.full_attention_interval`, `{arch}.shortconv.*`, `{arch}.wkv.*`,
    a per-layer `{arch}.attention.head_count_kv` holding a 0, or an architecture of
    `HYBRID_ARCHITECTURES`; a mixture of experts when `{arch}.expert_count > 1` (noted besides
    on a hybrid); `unknown` without `general.architecture`."""
    meta = meta or {}
    arch = meta.get("general.architecture")
    empty: dict[str, Any] = dict.fromkeys(("name", *ARCHITECTURE_FIGURES))
    if not isinstance(arch, str) or not arch:
        return empty | {"family": "unknown"}
    prefix = f"{arch}."

    def key(name: str) -> Any:
        return meta.get(prefix + name)

    kv = key("attention.head_count_kv")
    hybrid = (
        arch in HYBRID_ARCHITECTURES
        or prefix + "full_attention_interval" in meta
        or any(k.startswith(prefix + p) for k in meta for p in HYBRID_KEY_PREFIXES)
        or (isinstance(kv, list) and 0 in kv)
    )
    experts = positive_size(key("expert_count"))
    moe = experts is not None and experts > 1
    interval = positive_size(key("full_attention_interval")) if hybrid else None
    if hybrid and interval is None and isinstance(kv, list):
        interval = _regular_interval(kv)
    width = positive_size(key("expert_feed_forward_length")) if moe else None
    return empty | {
        "name": arch,
        "family": "hybrid" if hybrid else "moe" if moe else "dense",
        "attention_interval": interval,
        "kv_head_count": positive_size(kv),
        "feed_forward_length": width or positive_size(key("feed_forward_length")),
        "expert_count": experts if moe else None,
        "expert_used_count": positive_size(key("expert_used_count")) if moe else None,
    }


def _with_figures(values: dict[str, Any], lang: str) -> dict[str, Any]:
    figures = {
        name: lang_int(values[name], lang) if values[name] else None
        for name in ARCHITECTURE_FIGURES
    }
    return dict(values) | {"figures_text": figures}


def architecture_from_header(
    meta: dict[str, Any] | None, *, lang: str = config.DEFAULT_LANGUAGE
) -> dict[str, Any]:
    """`llm_tokenized.dimensions.architecture` (`LlmArchitecture`): `classify_header`'s
    values and their figures in `lang`. Never raises: a header absent says `unknown`."""
    return _with_figures(classify_header(meta), lang)


@cache
def _header_family(path: str, mtime_ns: int) -> dict[str, Any]:
    return classify_header(gguf_meta.try_read_metadata(path))


def read_architecture(
    path: str | Path | None, *, lang: str = config.DEFAULT_LANGUAGE
) -> dict[str, Any]:
    """`architecture_from_header` of the GGUF file at `path`, its header read once per
    modification time (a 2 GB file's header, at each tokenization otherwise); `unknown`
    when the file is absent or not a readable GGUF."""
    try:
        mtime = Path(path).stat().st_mtime_ns if path else None
    except (OSError, ValueError):
        mtime = None
    if mtime is None:
        return architecture_from_header(None, lang=lang)
    return _with_figures(_header_family(str(path), mtime), lang)


read_architecture.cache_clear = _header_family.cache_clear  # type: ignore[attr-defined]


def dimensions_fr(values: dict[str, Any], *, lang: str = config.DEFAULT_LANGUAGE) -> str:
    """One sentence of the diagram, in `lang`: what a token becomes, with the figures known
    (`values`: `dimensions_payload`'s, built in the same language)."""
    width, layers = (
        values.get("figures_text", {}).get("embedding_length"),
        values.get("layer_count"),
    )
    if not width:
        return msg("llm_lab.width_unknown", lang)
    if layers:
        return msg("llm_lab.vector_layers", lang, width=width, layers=lang_int(layers, lang))
    return msg("llm_lab.vector", lang, width=width)


class RecordedCandidate(_Strict):
    text: str
    p: float
    p_sampled: float
    kept: bool
    chosen: bool


class RecordedToken(_Strict):
    text: str
    candidates: list[RecordedCandidate]


class RecordedLane(_Strict):
    temperature: float
    status: Literal["completed", "limit"]
    tokens: list[RecordedToken]


class RecordedModel(_Strict):
    id: str
    sha256: str


class GenerationExample(_Strict):
    """S6: `content/llm_generation_example.json`, two texts recorded in the witness, shown by
    stage 4 when it cannot calculate. No text of the interface: the same in every language."""

    model: RecordedModel
    takes: int = Field(ge=1)  # the recordings made, this one chosen among them
    prompt: str
    a: RecordedLane
    b: RecordedLane


def load_generation_example() -> GenerationExample:
    """Read again at each call (a few Kb). Raises on an absent or invalid file."""
    path = config.content_dir() / "llm_generation_example.json"
    return GenerationExample.model_validate_json(path.read_text(encoding="utf-8"))
