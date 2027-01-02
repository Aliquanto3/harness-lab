"""The RAG workshop's changed work copy never reaches a cloud model (V1.2's SPEC: « un modèle
cloud (génération, juge, décision) ne reçoit que le corpus fictif Exemplia »).

Real code throughout: a scripted provider stands for the network, and its requests' bodies are
read for a sentence only the work copy holds."""

from __future__ import annotations

import pytest
from pydantic import SecretStr
from test_cloud import GROQ_TEXT, SENTINEL, Provider
from test_rag_evaluation import live_run
from test_rag_lab import QUESTION, ended, run, run_status, stage
from test_rag_lab_decision import classifier_config, place_classifier
from test_rag_lab_generation import local_with_clouds
from test_rag_lab_no_index import cloud, index, lab, preset, update  # noqa: F401 (fixture)
from test_rag_lab_self_rag import Gate

from harness_lab import config
from harness_lab.messages import render
from harness_lab.rag import lab as rag_lab
from harness_lab.rag import set_aside, workcopy
from harness_lab.session.app_session import AppSession, SendRefused

PRIVATE = "Le mot de passe du coffre de Zorglub est tournesol."
SKIPPED = (
    "Étape sautée, rien n'est envoyé : la copie de travail du corpus est modifiée, et un modèle "
    "cloud ne reçoit que le corpus fictif livré. Revenez à l'état livré (Coûts en trois temps), "
    "ou choisissez un modèle local."
)


def change_copy(session: AppSession) -> None:
    content = session._rag_content
    copy = workcopy.apply(
        content, workcopy.load("fr"), "modify", "mots_de_passe", "", f"{PRIVATE} {QUESTION}"
    )
    workcopy.save(copy, "fr")


def bodies(provider) -> str:  # noqa: ANN001
    return "\n".join(r.content.decode("utf-8") for r in provider.requests)


CHAINS = [
    key
    for family in rag_lab.PRESET_FAMILIES.values()
    for key in family
    if key != "cag"  # refused in the cloud whatever the corpus
]


@pytest.mark.parametrize("key", CHAINS)
def test_no_chain_sends_the_work_copy_to_the_active_cloud_model(index, key):  # noqa: F811
    place_classifier()  # Self-RAG and Corrective RAG decide with it
    session, provider = cloud(index, tpm=False)
    decision = {"rag_lab": {"decision": {"classifier": classifier_config()}}}
    session.cfg = config.Config(values=config._deep_merge(session.cfg.values, decision))
    session._decision_classifier_factory = lambda model: Gate()
    session._decision_installed = lambda: True
    change_copy(session)
    events = run(session, QUESTION, preset(session, key))
    assert "Zorglub" not in bodies(provider)
    generation = ended(events, "generation")
    assert generation["status"] == "skipped"
    assert run_status(events) == "ok"
    session.close()


def test_the_shipped_chain_says_why_and_generates_again_once_the_corpus_is_restored(index):  # noqa: F811
    session, provider = cloud(index, tpm=False)
    change_copy(session)
    events = run(session, QUESTION)
    assert ended(events, "generation")["error_text"] == SKIPPED
    assert provider.requests == []
    session.reset_rag_lab_copy()
    assert ended(run(session, QUESTION), "generation")["status"] == "ok"
    assert len(provider.requests) == 1
    session.close()


def test_a_cloud_model_chosen_in_the_stage_is_skipped_too_the_local_one_reads_the_copy(index):  # noqa: F811
    provider = Provider(GROQ_TEXT)
    session = local_with_clouds(index, provider, window=16384)
    change_copy(session)
    chain = preset(session, "dense")
    assert ended(run(session, QUESTION, chain), "generation")["status"] == "ok"
    stage(chain, "generation").option = "model:groq"
    generation = ended(run(session, QUESTION, chain), "generation")
    assert (generation["status"], generation["error_text"]) == ("skipped", SKIPPED)
    assert provider.requests == []
    session.close()


def test_the_question_alone_is_still_rewritten_by_the_cloud_model(index):  # noqa: F811
    session, provider = cloud(index, tpm=False)
    change_copy(session)
    chain = preset(session, "dense")
    chain.stages.insert(3, rag_lab.Stage(id="q1", kind="query", option="hyde"))
    events = run(session, QUESTION, chain)
    assert ended(events, "query")["status"] == "ok"
    assert len(provider.requests) == 1 and QUESTION in bodies(provider)
    session.close()


REBUILT = [
    ("pageindex", "pageindex"),
    ("graphrag", "graph"),
    ("raptor", "raptor"),
    ("llm_wiki", "wiki"),
]


@pytest.mark.parametrize(("key", "target"), REBUILT)
def test_the_first_update_of_a_rebuilt_structure_sends_nothing(index, key, target):  # noqa: F811
    """The copy is still the shipped corpus when the update starts: its text counts already."""
    session, provider = cloud(index, tpm=False)
    chain = preset(session, key)
    session.rebuild_rag_lab_contexts(chain, target)
    session.join()
    assert provider.requests, "the shipped corpus may be rebuilt by a cloud model"
    provider.requests.clear()
    assert workcopy.load("fr").empty
    events = update(session, "modify", "teletravail", "", PRIVATE, pipeline=chain)
    assert run_status(events) == "ok"
    assert provider.requests == []
    assert not workcopy.load("fr").empty
    # The structure is updated by the rule: its part is not skipped for want of the model.
    statuses = {
        e.payload["kind"]: e.payload["status"] for e in events if e.kind == "rag_lab_stage_ended"
    }
    assert statuses and set(statuses.values()) == {"ok"}, statuses
    session.close()


@pytest.mark.parametrize("target", rag_lab.RebuildRun.TARGETS)
def test_a_rebuild_is_refused_and_the_card_says_why(index, target):  # noqa: F811
    session, provider = cloud(index, tpm=False)
    assert session._rag_lab_contexts()["graph"]["rebuild_blocked_text"] is None
    change_copy(session)
    with pytest.raises(SendRefused) as refused:
        session.rebuild_rag_lab_contexts(None, target)
    assert render(refused.value.reason_text, "fr").startswith(
        "Reconstruction indisponible : la copie"
    )
    assert session._rag_lab_contexts()["graph"]["rebuild_blocked_text"].startswith(
        "Reconstruction indisponible"
    )
    assert session.state == "idle" and provider.requests == []
    session.close()


def test_a_cloud_judge_never_reads_a_run_of_the_work_copy(index):  # noqa: F811
    provider = Provider(GROQ_TEXT)
    session = local_with_clouds(index, provider)
    entry = session.cfg.cloud_model("mistral")
    config.write_api_key(entry.id, entry.host, SecretStr(SENTINEL))
    change_copy(session)
    run(session, QUESTION)  # lab1, by the local model: its passages come from the copy
    session.reset_rag_lab_copy()  # the run keeps what it read
    with pytest.raises(SendRefused) as refused:
        session.judge_rag_lab_run(
            live_run(), role="cloud", judge_id="mistral", criterion="faithfulness"
        )
    assert render(refused.value.reason_text, "fr").startswith("Juge cloud indisponible")
    assert session.state == "idle" and provider.requests == []
    session.close()


def test_the_copy_runs_are_forgotten_with_their_generator(index):  # noqa: F811
    session = lab(index)
    change_copy(session)
    for n in range(session.MAX_RAG_JUDGED + 5):
        session._remember_generator(f"y{n}")
    assert session._rag_copy_runs == set(session._rag_generators)
    session.close()


def test_the_options_say_it_before_the_run(index):  # noqa: F811
    session, _ = cloud(index, tpm=False)

    def note(kind: str, option: str) -> str:
        options = session._rag_lab_catalog(rag_lab.load_lab_content()).options
        return render(options[(kind, option)].note_text or "", "fr")

    assert note("generation", "active") == ""
    change_copy(session)
    for kind, option in (
        ("generation", "active"),
        ("generation", "model:groq"),
        ("context", "agent_loop"),
    ):
        assert note(kind, option).startswith("Copie de travail modifiée : avec un modèle cloud")
    session.close()


# ---------- the second opinion's findings ----------


def test_the_summary_compressor_never_sends_the_extracts_of_the_copy(index):  # noqa: F811
    session, provider = cloud(index, tpm=False)
    chain = preset(session, "dense")
    stage(chain, "context").option = "compress"
    session._compressor = session._variant_compressor("abstractive")
    session.cfg = config.Config(values=session.cfg.values | {"compression": {"min_chars": 10}})
    run(session, QUESTION, chain)
    assert len(provider.requests) > 1  # the shipped corpus: each extract, then the answer
    provider.requests.clear()
    change_copy(session)
    context = ended(run(session, QUESTION, chain), "context")
    assert provider.requests == []
    assert context["status"] == "ok" and "réécrit les extraits" in context["warning_text"]
    options = session._rag_lab_catalog(rag_lab.load_lab_content()).options
    assert "réécrit les extraits" in render(options[("context", "compress")].note_text, "fr")
    session.close()


@pytest.mark.parametrize("target", rag_lab.RebuildRun.TARGETS)
def test_what_is_rebuilt_from_the_copy_leaves_with_it(index, target):  # noqa: F811
    session = lab(index)
    live = set_aside.KINDS[target]("fr")
    session.rebuild_rag_lab_contexts(None, target)
    session.join()
    if not live.is_file():  # the graph: the scripted model's extraction is unreadable
        live.parent.mkdir(parents=True, exist_ok=True)
        live.write_text("# livré", encoding="utf-8")
    shipped = live.read_bytes()
    update(session, "modify", "mots_de_passe", "", PRIVATE)
    assert not workcopy.load("fr").empty
    live.parent.mkdir(parents=True, exist_ok=True)
    live.write_text(f"# {PRIVATE}", encoding="utf-8")  # whatever was rebuilt from the copy
    session.reset_rag_lab_copy()
    assert live.read_bytes() == shipped
    assert not set_aside.folder_of("fr").exists()
    session.close()


def test_a_copy_changed_by_an_earlier_version_keeps_no_rebuilt_file(index):  # noqa: F811
    session = lab(index)
    change_copy(session)  # saved without anything set aside
    live = set_aside.KINDS["contexts"]("fr")
    live.parent.mkdir(parents=True, exist_ok=True)
    live.write_text(f"# {PRIVATE}", encoding="utf-8")
    session.reset_rag_lab_copy()
    assert not live.exists()
    session.close()


def test_an_added_document_deleted_again_brings_the_rebuilt_files_back(index):  # noqa: F811
    session = lab(index)
    live = set_aside.KINDS["contexts"]("fr")
    live.parent.mkdir(parents=True, exist_ok=True)
    live.write_text("# livré", encoding="utf-8")
    update(session, "add", "coffre", "Coffre", PRIVATE)
    assert set_aside.folder_of("fr").is_dir()
    live.write_text(f"# {PRIVATE}", encoding="utf-8")
    update(session, "delete", "coffre")
    assert workcopy.load("fr").empty
    assert live.read_text(encoding="utf-8") == "# livré"
    session.close()


def test_a_structure_put_back_to_the_shipped_one_does_not_return(index):  # noqa: F811
    session = lab(index)
    live = set_aside.KINDS["contexts"]("fr")
    live.parent.mkdir(parents=True, exist_ok=True)
    live.write_text("# livré", encoding="utf-8")
    update(session, "modify", "mots_de_passe", "", PRIVATE)
    session.reset_rag_lab_contexts()
    session.reset_rag_lab_copy()
    assert not live.exists()
    session.close()
