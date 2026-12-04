"""Cek ekspansi kueri Indonesia -> Inggris di CBF (opt-in, hanya jalur web).

Jalankan dari root repo:  python tests/test_cbf_query_expansion.py
Tanpa pytest — assert biasa; exit code != 0 kalau ada yang gagal.
"""
import io
import os
import subprocess
import sys
import types
from collections import Counter

import pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src", "modeling"))
sys.path.insert(0, os.path.join(ROOT, "src", "api"))

from cbf import _ID_EN_TERMS, ContentBasedFilter, expand_query_id  # noqa: E402

# Commit origin/main sebelum ekspansi kueri — acuan jalur riset (experiment.py).
BASE_SHA = "5b04cf91c44b09c8d3c76fbaf83012c1601cc967"
# (preferensi, budget, n_days) persis SCENARIOS di src/modeling/experiment.py
RESEARCH = [("museum sejarah budaya", "menengah", 1),
            ("theme park zoo aquarium", "bebas", 3),
            ("museum taman pantai monumen", "menengah", 5)]
FUN = {"Theme Park", "Zoo", "Aquarium", "Water Park"}
ID_QUERY = "taman hiburan kebun binatang akuarium"
# Kontrak kamus: kueri -> padanan Inggris yang HARUS ditambahkan di belakang.
EXPANSIONS = {
    ID_QUERY: "theme park amusement zoo aquarium",
    "pantai": "beach",
    "masjid": "mosque",
    "gereja": "church",
    "kebun binatang": "zoo",
    "akuarium": "aquarium",
    "taman air": "water park",
}


def _git_show(path):
    return subprocess.check_output(
        ["git", "show", f"{BASE_SHA}:{path}"], cwd=ROOT)


def _base_module(name, path):
    mod = types.ModuleType(name)
    mod.__file__ = os.path.join(ROOT, path)
    exec(compile(_git_show(path).decode("utf-8"), name, "exec"), mod.__dict__)
    return mod


def _baseline_cbf():
    """ContentBasedFilter yang SELURUHNYA dari BASE_SHA: cbf.py, config.py dan
    CSV venue (butuh git + riwayat commit). Perubahan config/CSV di working
    tree jadi ikut terdeteksi, bukan hanya perubahan cbf.py."""
    base_config = _base_module("config_base", "config.py")
    head_config = sys.modules["config"]
    sys.modules["config"] = base_config      # `import config` milik cbf.py base
    try:
        base_cbf = _base_module("cbf_base", "src/modeling/cbf.py")
    finally:
        sys.modules["config"] = head_config
    assert base_cbf.config is base_config
    csv = _git_show(base_config.CLUSTERED_VENUES_CSV)
    return base_cbf.ContentBasedFilter(io.BytesIO(csv))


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


def _assert_expands(query, english):
    """Teks asli utuh sebagai awalan + tepat token padanan (urutan bebas)."""
    out = expand_query_id(query)
    assert out.startswith(f"{query} "), (query, out)
    assert Counter(out[len(query) + 1:].split()) == Counter(english.split()), \
        (query, out)


def test_expansion_contract(cbf):
    assert _ID_EN_TERMS["kebun binatang"] == "zoo"
    for query, english in EXPANSIONS.items():
        _assert_expands(query, english)
    print(f"PASS kontrak: {len(EXPANSIONS)} kueri mendapat padanan Inggris "
          "yang diharapkan")
    # tanda hubung & deret whitespace (spasi ganda, tab, newline) tidak boleh
    # memecah frasa; teks asli pengguna tetap utuh di keluaran
    for raw, english in [("taman  hiburan", "theme park amusement"),
                         ("taman\thiburan", "theme park amusement"),
                         ("taman \n hiburan", "theme park amusement"),
                         ("  kebun   binatang\t", "zoo"),
                         ("taman  air", "water park"),
                         ("taman-hiburan", "theme park amusement"),
                         ("Kebun-Binatang", "zoo"),
                         ("taman - air", "water park")]:
        _assert_expands(raw, english)
    double = ID_QUERY.replace("taman ", "taman  ")
    assert double != ID_QUERY
    assert cbf.candidates(3, double, "bebas", expand_query=True) == \
        cbf.candidates(3, ID_QUERY, "bebas", expand_query=True)
    # tokenizer TF-IDF (token_pattern [^:\s]+) menyimpan "taman-hiburan" utuh,
    # jadi vektornya tak identik dgn versi berspasi -> cek ambang AC2 saja
    hyphen = "taman-hiburan kebun-binatang akuarium"
    ids, _ = cbf.candidates(3, hyphen, "bebas", expand_query=True)
    cat = cbf.df.set_index("venue_id")["venue_category"]
    n_fun = sum(cat[v] in FUN for v in ids)
    assert n_fun >= 6, (hyphen, n_fun)
    print("PASS whitespace/tanda hubung: spasi ganda/tab/newline/'-' tetap "
          f"cocok sebagai frasa ({hyphen!r}: {n_fun}/36 kandidat wahana)")


def test_phrase_consumed_before_single_word(cbf):
    # "taman hiburan" tidak boleh ikut memicu "taman" -> park garden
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


def _handed_to_optimizer(svc, **kwargs):
    """(ids, satisfaction) yang diserahkan build_itinerary ke TTDPProblem."""
    class Captured(Exception):
        pass

    def spy(ids, **kw):
        raise Captured(list(ids), dict(kw["satisfaction"]))

    real, svc.TTDPProblem = svc.TTDPProblem, spy
    try:
        svc.build_itinerary(**kwargs)
    except Captured as c:
        return c.args
    finally:
        svc.TTDPProblem = real
    raise AssertionError("build_itinerary tidak membuat TTDPProblem")


def test_service_passes_expand_flag():
    """Jalur web (itinerary_service) wajib memakai ekspansi di kedua mode."""
    import itinerary_service as svc
    cbf = svc.cbf
    common = dict(preference_text=ID_QUERY, budget="bebas", n_days=3,
                  start_day="Sabtu", hotel_id=0)

    # mode otomatis -> cbf.candidates(..., expand_query=True)
    want = cbf.candidates(3, ID_QUERY, "bebas", expand_query=True)
    assert want != cbf.candidates(3, ID_QUERY, "bebas")      # cek ini bermakna
    got = _handed_to_optimizer(svc, venue_ids=None, **common)
    assert got == want, "mode otomatis: kandidat/satisfaction bukan hasil ekspansi"
    print("PASS service otomatis: 36 kandidat + satisfaction == "
          "cbf.candidates(expand_query=True)")

    # mode manual -> cbf.score(..., expand_query=True)
    df = cbf.df
    chosen = df[df["name"].str.contains(
        "Dunia Fantasi|Ragunan Zoo|SeaWorld Indonesia")]["venue_id"].tolist()
    assert len(chosen) == 3, chosen

    def sat_of(**kw):
        scored = cbf.score(ID_QUERY, "bebas", **kw)
        return dict(zip(scored["venue_id"], scored["satisfaction"]))
    on, off = sat_of(expand_query=True), sat_of()
    assert all(on[v] > off[v] for v in chosen)               # cek ini bermakna
    ids, sat = _handed_to_optimizer(svc, venue_ids=chosen, **common)
    assert ids == chosen and sat == {v: float(on[v]) for v in chosen}, \
        "mode manual: satisfaction bukan hasil ekspansi"
    print("PASS service manual: satisfaction 3 venue pilihan == "
          "cbf.score(expand_query=True)")



def test_http_itinerary():
    """Ujung ke ujung lewat HTTP (acceptance 5): entrypoint Vercel app.py ->
    rute POST /itinerary -> service -> optimizer. Rute hilang = 404 = gagal."""
    from fastapi.testclient import TestClient    # butuh httpx (requirements-dev)
    from app import app
    r = TestClient(app).post("/itinerary", json={
        "preference_text": ID_QUERY, "budget": "bebas", "n_days": 3,
        "start_day": "Sabtu", "hotel_id": 0, "venue_ids": None})
    assert r.status_code == 200, (r.status_code, r.text[:300])
    out = r.json()
    fun = [v["name"] for d in out["days"] for v in d["visits"]
           if v["type"] == "visit" and v["venue_category"] in FUN]
    assert len(fun) >= 3, fun
    print(f"PASS HTTP POST /itinerary 200: {len(fun)} wahana dikunjungi "
          f"dari {out['summary']['n_visited']}")


if __name__ == "__main__":
    os.chdir(ROOT)      # config memakai path data relatif thd root repo
    cbf = ContentBasedFilter()
    test_research_path_unchanged(cbf)
    test_indonesian_query_reaches_fun_venues(cbf)
    test_single_terms(cbf)
    test_english_query_unaffected(cbf)
    test_phrase_consumed_before_single_word(cbf)
    test_expansion_contract(cbf)
    test_service_passes_expand_flag()
    test_http_itinerary()
    print("SEMUA CEK LULUS")
