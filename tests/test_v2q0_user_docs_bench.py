"""V2 story Q0: the user documents bench, pure logic and dry run. No docling-rs, no model."""
# ruff: noqa: E501

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import zipfile
from io import BytesIO
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[1] / "tools" / "bench" / "v2q0_user_docs_bench.py"


def _load():
    spec = importlib.util.spec_from_file_location("v2q0_bench_under_test", PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


b = _load()
BASE = [
    (
        "Doc",
        "Le coffre de mots de passe exige douze caracteres.\n\nUn mot de passe change tous les ans.",
    )
]


def test_dry_run_without_docling(tmp_path):
    r = b.dry_run(tmp_path)
    assert r["dry_run"] is True
    assert r["files"] == ["blank.pdf", "tables.pdf", "text.docx"]
    assert r["reads"]["tables.pdf"] == {"pages": 1, "words_found": 1.0}
    assert r["reads"]["blank.pdf"]["text_chars"] == 0
    assert r["reads"]["text.docx"]["cells_in_text"] is True
    idx = r["index"][0]
    assert idx["embedder"] == "fake" and idx["files"] == 20 and idx["chunks"] >= 20
    assert idx["chars"] == b.INDEX_SIZES[0] // 10
    assert idx["fits_budget"] is True
    assert r["hostile"]["docx_trop_gros"]["stopped_on_bound"] is True
    assert r["hostile"]["docx_trop_gros"]["stream_stopped_on_bound"] is True
    assert r["hostile"]["pdf_500_pages"]["pages"] == 20
    # nothing measured: no verdict, the route waits for the real run
    assert r["verdict"]["route"] == "a_mesurer"
    assert set(r["verdict"]["criteria"].values()) == {None}


def test_dry_run_command_prints_json(capsys):
    assert b.main(["dry-run"]) == 0
    assert json.loads(capsys.readouterr().out)["dry_run"] is True


def test_real_runs_refuse_without_confirm_idle():
    for cmd in ("index", "hostile", "models", "readers"):
        with pytest.raises(SystemExit) as e:
            b.main([cmd])
        assert "--confirm-idle" in str(e.value)


def test_make_texts_total_is_exact():
    out = b.make_texts(50_003, 20, BASE)
    assert len(out) == 20
    assert sum(len(t) for _, t in out) == 50_003
    assert out[0][0] == "Document 01"
    with pytest.raises(ValueError):
        b.make_texts(5, 20, BASE)
    with pytest.raises(ValueError):
        b.make_texts(100, 2, [])


def test_text_pdf_roundtrip_and_pages():
    pdf = b.make_text_pdf("Premier paragraphe de test.\n\nSecond (avec parentheses).", pages=2)
    assert pdf.startswith(b"%PDF") and b.pdf_page_count(pdf) == 2
    text = b.naive_pdf_text(pdf)
    assert "Premier paragraphe de test." in text and "(avec parentheses)." in text


def test_blank_pdf_has_no_text_and_many_pages():
    assert b.naive_pdf_text(b.make_blank_pdf(3)).strip() == ""
    assert b.pdf_page_count(b.make_many_pages_pdf(500)) == 500


def test_naive_pdf_refuses_renamed_file():
    with pytest.raises(ValueError, match="ne correspond pas"):
        b.naive_pdf_text(b.png_gray(1, 1, b"\x00"))


def test_scanned_pdf_embeds_an_image_and_no_text():
    pdf = b.build_pdf([b""], [(4, 4, bytes(16))])
    assert b"/Subtype /Image" in pdf and b.naive_pdf_text(pdf) == ""


def test_sniff_and_extension():
    png = b.png_gray(1, 1, b"\x00")
    assert png.startswith(b"\x89PNG") and b.sniff_kind(png) == "png"
    assert b.sniff_kind(b"\xff\xd8\xff\xe0abc") == "jpeg"
    assert b.sniff_kind(b.docx_bytes(["x"])) == "zip"
    assert not b.extension_matches("page.pdf", png)
    assert b.extension_matches("page.png", png)
    assert b.extension_matches("a.docx", b.docx_bytes(["x"]))
    assert not b.extension_matches("a.exe", b"MZ")


def test_docx_reads_text_and_table():
    text = b.read_docx_bounded(b.docx_bytes(["Bonjour & merci"], b.REF_TABLE))
    assert "Bonjour & merci" in text
    assert "EX-205 | 7 | 89 |" in text


def test_read_bounded_stops_on_the_bound_not_after():
    class Endless:
        def __init__(self):
            self.read_bytes = 0

        def read(self, n):
            self.read_bytes += n
            return b"a" * n

    s = Endless()
    with pytest.raises(b.DocTooLarge, match="décompressé > 2097152"):
        b.read_bounded(s, 2 * 1024 * 1024)
    assert s.read_bytes == 3 * 1024 * 1024  # stops at the first block past the bound
    assert b.read_bounded(BytesIO(b"abc"), 3) == b"abc"  # exactly the bound is fine


def test_docx_bomb_declared_size_refused_and_stream_guard():
    bomb = b.docx_bomb_bytes(3 * 1024 * 1024)
    assert len(bomb) < 100_000  # a few KB on disk
    with pytest.raises(b.DocTooLarge, match="déclaré 3145728"):
        b.read_docx_bounded(bomb, 1024 * 1024)
    with zipfile.ZipFile(BytesIO(bomb)) as z, z.open("word/document.xml") as f:
        with pytest.raises(b.DocTooLarge):
            b.read_bounded(f, 1024 * 1024)
    # under the bound it is read whole
    assert len(b.read_docx_bounded(b.docx_bomb_bytes(200_000), 1024 * 1024)) > 0


def test_words_found_rate_values():
    assert b.words_found_rate("un deux trois quatre", "Un DEUX trois") == 0.75
    assert b.words_found_rate("", "x") == 1.0
    assert b.words_found_rate("alpha", "") == 0.0


def test_parse_md_tables_and_table_read():
    md = "texte\n\n| Reference | Quantite | Prix |\n|---|---|---|\n| EX-100 | 12 | 340 |\n| EX-205 | 7 | 89 |\n| EX-318 | 30 | 1250 |\n\nfin"
    tables = b.parse_md_tables(md)
    assert len(tables) == 1 and len(tables[0]) == 4 and tables[0][1] == ["EX-100", "12", "340"]
    assert b.table_read(md) is True
    assert b.table_read(md.replace("| 7 |", "| 8 |")) is False  # one wrong cell
    assert b.table_read(md.replace("| EX-318 | 30 | 1250 |\n", "")) is False  # a row missing
    assert b.table_read("sans tableau") is False


def test_fits_budget_bounds():
    assert b.fits_budget(4096) is True
    assert b.fits_budget(4097) is False
    assert b.fits_budget(None) is None


def test_ocria_nano_needs_option_and_acceptance():
    assert "liteparse_ocria" not in b.selected_readers(None, False, False)
    assert "liteparse_ocria" not in b.selected_readers(None, True, False)
    assert "liteparse_ocria" not in b.selected_readers(None, False, True)
    assert "liteparse_ocria" in b.selected_readers(None, True, True)
    assert b.selected_readers(["pypdf"], True, True) == ["pypdf"]


def _result(
    text_peak=60, text_spp=0.2, ocr_peak=2500, ocr_spp=8.0, words=0.95, table=True, lic=True
):
    def row(peak, spp, w, t):
        return {
            "peak_rss_mb": peak,
            "seconds_per_page": spp,
            "words_found": w,
            "table_read": t,
            "error": None,
        }

    return {
        "install_ok": True,
        "install_as_admin": False,
        "licences_commerciales_ok": lic,
        "registry": {"passes": True},
        "readers": {
            "docling_text": {"text.pdf": row(text_peak, text_spp, 1.0, False)},
            "docling_layout": {"tables.pdf": row(2000, 5, 1.0, table)},
            "docling_layout_ocr": {
                "scanned.pdf": row(ocr_peak, ocr_spp, words, False),
                "tables.pdf": row(ocr_peak, ocr_spp, 1.0, table),
            },
        },
    }


def test_verdict_full_route_and_each_threshold():
    v = b.verdict(_result())
    assert v["route"] == "docling_rs_complet"
    assert v["criteria"]["texte_seul"] is True and v["criteria"]["scan_90_pct"] is True
    # at the bounds it still passes
    assert (
        b.verdict(_result(text_peak=300, text_spp=1.0, ocr_peak=3072, ocr_spp=15.0, words=0.90))[
            "route"
        ]
        == "docling_rs_complet"
    )
    # one over each bound fails its criterion
    assert b.verdict(_result(text_peak=301))["route"] == "repli_pypdf_stdlib_pypdfium2"
    assert b.verdict(_result(text_spp=1.01))["criteria"]["texte_seul"] is False
    assert b.verdict(_result(ocr_peak=3073))["criteria"]["mise_en_page_ocr"] is False
    assert b.verdict(_result(ocr_spp=15.1))["criteria"]["mise_en_page_ocr"] is False
    assert b.verdict(_result(words=0.89))["criteria"]["scan_90_pct"] is False


def test_verdict_routes_text_only_and_fallback():
    assert b.verdict(_result(words=0.5))["route"] == "docling_rs_texte_seul"
    assert b.verdict(_result(table=False))["route"] == "docling_rs_texte_seul"
    assert b.verdict(_result(lic=False))["route"] == "repli_pypdf_stdlib_pypdfium2"
    assert b.verdict({})["route"] == "a_mesurer"


def test_report_without_measure_says_what_to_run():
    text = b.render_report({})
    assert text.index("À lancer et à décider") < text.index("## Verdict")
    for cmd in (
        "index --confirm-idle",
        "hostile --confirm-idle",
        "models --confirm-idle",
        "readers --confirm-idle",
        "--accept-ocria-license",
    ):
        assert cmd in text
    assert "à mesurer" in text and "OCRia-nano Model License" in text
    assert "docling-rs 2.114.0" in text


def test_report_with_measures_shows_route_and_numbers():
    res = _result()
    res["readers"]["docling_text"]["text.pdf"].update(pages=3, error=None)
    for reader in res["readers"].values():
        for r in reader.values():
            r.setdefault("pages", 1)
    text = b.render_report(res)
    assert "Voie : **docling-rs complet" in text
    assert (
        "| docling-rs, texte seul (text_layer_only) | text.pdf | 3 | 60 | 0.2 | 100% | False |  |"
        in text
    )


def test_report_command_writes_the_spec_file(tmp_path, monkeypatch):
    monkeypatch.setattr(b, "REPORT_PATH", tmp_path / "spec" / "rapport-banc-q0.md")
    (tmp_path / "spec").mkdir()
    (tmp_path / "r").mkdir()
    (tmp_path / "r" / "results.json").write_text(
        json.dumps(_result() | {"readers": {}}), encoding="utf-8"
    )
    monkeypatch.setattr(b, "ROOT", tmp_path)
    assert b.cmd_report(argparse.Namespace(results_dir=str(tmp_path / "r"))) == 0
    assert (
        (tmp_path / "spec" / "rapport-banc-q0.md")
        .read_text(encoding="utf-8")
        .startswith("# Rapport du banc Q0")
    )


def test_install_as_admin_proves_nothing_and_registry_refusal_blocks_full_route():
    res = _result()
    res["install_as_admin"] = True
    assert b.verdict(res)["criteria"]["install_sans_admin"] is None
    assert b.verdict(res)["route"] == "a_mesurer"
    res = _result()
    res["registry"] = {"passes": False}
    assert b.verdict(res)["route"] == "docling_rs_texte_seul"
    res = _result()
    del res["registry"]
    assert b.verdict(res)["route"] == "a_mesurer"


def test_report_survives_error_rows():
    """A child that failed (fastembed absent, timeout) leaves a row with only `error`."""
    res = _result()
    res["index"] = [{"error": "aucune sortie JSON", "embedder": "atelier", "chars": 50000}]
    res["readers"]["pypdf"] = {"text.pdf": {"error": "délai de 7200 s dépassé"}}
    res["hostile"] = None
    text = b.render_report(res)
    assert "| atelier | 50000 | — |" in text
    assert "délai de 7200 s dépassé" in text


def test_registry_check_uses_the_real_load_registry():
    mib = 1 << 20
    ok = b.registry_check(
        2800,
        budget=4096 * mib,
        margin_bytes=256 * mib,
        harness_base_mb=300,
        model_cost_bytes=2900 * mib,
        model_share_bytes=2600 * mib,
        model_label="qwen3-4b.gguf",
    )
    # 300 + 2600 held, + 2800 for the reader: over 4 096 Mo
    assert ok["passes"] is False and ok["refusal"]
    small = b.registry_check(
        700,
        budget=4096 * mib,
        margin_bytes=256 * mib,
        harness_base_mb=300,
        model_cost_bytes=2900 * mib,
        model_share_bytes=2600 * mib,
        model_label="qwen3-4b.gguf",
    )
    assert small["passes"] is True and small["refusal"] is None


def test_find_starter_gguf(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "mmproj-Qwen3-4B.gguf").write_bytes(b"x")
    (tmp_path / "sub" / "Qwen3-4B-Instruct-Q4_K_M.gguf").write_bytes(b"x")
    (tmp_path / "other.gguf").write_bytes(b"x")
    assert b.find_starter_gguf(tmp_path, "qwen3-4b").name == "Qwen3-4B-Instruct-Q4_K_M.gguf"
    assert b.find_starter_gguf(tmp_path, "") is None


def test_licence_ids_and_mirror_layout():
    manifest = {
        "artifacts": [
            {"name": "layout", "license": "Apache-2.0"},
            {"name": "table", "upstream": {"spdx": "CDLA-Permissive-2.0"}},
            {"name": "ocr", "licence": "Apache-2.0"},
        ]
    }
    assert b.licence_ids(manifest) == ["Apache-2.0", "CDLA-Permissive-2.0"]
    mapping = {"encoder.onnx": "models/tableformer/encoder.onnx", "x.onnx": "models/x.onnx"}
    assert b.mirror_layout(["models/tableformer/encoder.onnx", "models/other.bin"], mapping) == [
        ("encoder.onnx", "models/tableformer/encoder.onnx")
    ]


def test_licences_decision_and_reader_rows_merge(tmp_path):
    ns = argparse.Namespace(results_dir=str(tmp_path), decision="ok")
    assert b.cmd_licences(ns) == 0
    assert b._load_results(tmp_path)["licences_commerciales_ok"] is True
    b._save_reader_row(tmp_path, "readers", "pypdf", "text.pdf", {"error": None})
    b._save_reader_row(tmp_path, "readers", "docling_text", "text.pdf", {"error": None})
    b._save_reader_row(tmp_path, "readers", "pypdf", "tables.pdf", {"error": None})
    rd = b._load_results(tmp_path)["readers"]
    assert set(rd) == {"pypdf", "docling_text"} and set(rd["pypdf"]) == {"text.pdf", "tables.pdf"}
    with pytest.raises(SystemExit):
        b.cmd_licences(argparse.Namespace(results_dir=str(tmp_path), decision=None))


def test_default_results_dir_is_stable():
    assert b._out_dir(argparse.Namespace(results_dir=None)) == b.RESULTS_DIR / "v2q0"


def test_registry_command_is_known_and_waits_for_a_ocr_reading(tmp_path, capsys):
    assert b.main(["registry", "--results-dir", str(tmp_path)]) == 0
    assert "aucune lecture" in capsys.readouterr().out
