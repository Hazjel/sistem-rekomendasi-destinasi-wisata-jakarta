"""Cek ekspansi kueri Indonesia -> Inggris di CBF (opt-in, hanya jalur web).

Jalankan dari root repo:  python tests/test_cbf_query_expansion.py
Tanpa pytest — assert biasa; exit code != 0 kalau ada yang gagal.
"""
import os
import subprocess
import sys
import types

import pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src", "modeling"))

from cbf import ContentBasedFilter  # noqa: E402

# Commit origin/main sebelum ekspansi kueri — acuan jalur riset (experiment.py).
BASE_SHA = "5b04cf91c44b09c8d3c76fbaf83012c1601cc967"
# (preferensi, budget, n_days) persis SCENARIOS di src/modeling/experiment.py
RESEARCH = [("museum sejarah budaya", "menengah", 1),
            ("theme park zoo aquarium", "bebas", 3),
            ("museum taman pantai monumen", "menengah", 5)]
FUN = {"Theme Park", "Zoo", "Aquarium", "Water Park"}
ID_QUERY = "taman hiburan kebun binatang akuarium"


def _baseline_cbf():
    """ContentBasedFilter dari cbf.py di BASE_SHA (butuh git + riwayat commit)."""
    src = subprocess.check_output(
        ["git", "show", f"{BASE_SHA}:src/modeling/cbf.py"], cwd=ROOT)
    mod = types.ModuleType("cbf_base")
    mod.__file__ = os.path.join(ROOT, "src", "modeling", "cbf.py")
    exec(compile(src.decode("utf-8"), "cbf_base", "exec"), mod.__dict__)
    return mod.ContentBasedFilter()


def test_research_path_unchanged(cbf):
    base = _baseline_cbf()
    for pref, budget, n_days in RESEARCH:
        pd.testing.assert_frame_equal(cbf.score(pref, budget),
                                      base.score(pref, budget),
                                      check_exact=True)
        assert cbf.candidates(n_days, pref, budget) == \
            base.candidates(n_days, pref, budget), pref
        print(f"PASS 1 jalur riset identik: {pref!r} {budget} {n_days} hari")


def test_indonesian_query_reaches_fun_venues(cbf):
    ids, _ = cbf.candidates(3, ID_QUERY, "bebas", expand_query=True)
    cat = cbf.df.set_index("venue_id")["venue_category"]
    n_fun = sum(cat[v] in FUN for v in ids)
    assert len(ids) == 36 and n_fun >= 6, (len(ids), n_fun)
    scored = cbf.score(ID_QUERY, "bebas", expand_query=True)
    score_of = dict(zip(scored["name"], scored["cbf_score"]))
    for key in ("Dunia Fantasi", "Ragunan Zoo", "SeaWorld Indonesia"):
        hit = [s for n, s in score_of.items() if key in n]
        assert hit and min(hit) > 0, (key, hit)
    print(f"PASS 2 {ID_QUERY!r}: {n_fun}/36 kandidat wahana, "
          "Dufan/Ragunan/SeaWorld cbf_score > 0")


def test_single_terms(cbf):
    for term, category in [("pantai", "Beach"), ("masjid", "Mosque"),
                           ("gereja", "Church"), ("kebun binatang", "Zoo"),
                           ("akuarium", "Aquarium")]:
        top = cbf.score(term, "bebas", expand_query=True).head(10)
        n = int((top["venue_category"] == category).sum())
        assert n >= 1, (term, top["venue_category"].tolist())
        print(f"PASS 3 {term!r}: {n} {category} di top-10")


def test_english_query_unaffected(cbf):
    q = "theme park zoo aquarium"
    pd.testing.assert_frame_equal(cbf.score(q, "bebas", expand_query=True),
                                  cbf.score(q, "bebas"), check_exact=True)
    assert cbf.candidates(3, q, "bebas", expand_query=True) == \
        cbf.candidates(3, q, "bebas")
    print(f"PASS 4 kueri Inggris {q!r}: expand on == off")


def test_phrase_consumed_before_single_word(cbf):
    # "taman hiburan" tidak boleh ikut memicu "taman" -> park garden
    from cbf import _ID_EN_TERMS, expand_query_id
    vocab = cbf._tfidf.vocabulary_
    missing = {w for en in _ID_EN_TERMS.values() for w in en.split()
               if w not in vocab}
    assert not missing, f"target Inggris tidak ada di vocabulary: {missing}"
    out = expand_query_id("Taman Hiburan, kebun binatang")
    assert out.startswith("Taman Hiburan, kebun binatang "), out
    assert "garden" not in out and "zoo" in out and "theme" in out, out
    assert expand_query_id("open air museum") == "open air museum"
    print("PASS kamus: target ada di vocabulary; frasa multi-kata diproses "
          "dulu; kata asli dipertahankan")


if __name__ == "__main__":
    cbf = ContentBasedFilter()
    test_research_path_unchanged(cbf)
    test_indonesian_query_reaches_fun_venues(cbf)
    test_single_terms(cbf)
    test_english_query_unaffected(cbf)
    test_phrase_consumed_before_single_word(cbf)
    print("SEMUA CEK LULUS")
