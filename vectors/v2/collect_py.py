#!/usr/bin/env python3
"""조사 공통 테스트 2판 수집기 (Python 라이브러리용). Python 3.8+.

    python collect_py.py <adapter.py> <raw.json> [render.py]

어댑터 인터페이스는 1판과 같다(../collect_py.py 머리말). 2판에서 달라진 것:
- 불변 조사를 한글이 아닌 앞말에도 붙여 본다.
- 예외를 던지는 호출도 시간을 잰다.
- render.py가 있으면 문장 단위 항목을 돌린다. render.py는 `render(segments)` 하나를 내보낸다.
  segments는 ["t", 글자 그대로] / ["v", 값] / ["j", "받침형/무받침형"]의 목록이고, 라이브러리의 템플릿·문장 API로 조립한 문자열을 돌려준다.
"""
import importlib.util
import json
import os
import sys
import time
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def call(fn, *args):
    try:
        v = fn(*args)
        if v is not None and not isinstance(v, str):
            v = str(v)
        return {"v": v}
    except BaseException as e:  # noqa: BLE001
        if isinstance(e, (KeyboardInterrupt, SystemExit)):
            raise
        return {"e": "%s: %s" % (type(e).__name__, str(e)[:200])}


def real_word(row):
    if row[0] == "unicode" and row[4].startswith("NFD"):
        return unicodedata.normalize("NFD", row[1])
    return row[1]


def bench(fn, word, pair, budget=0.4):
    def once():
        try:
            fn(word, pair)
        except BaseException:  # noqa: BLE001
            pass
    once()
    n = 0
    t0 = time.perf_counter()
    while True:
        for _ in range(200):
            once()
        n += 200
        dt = time.perf_counter() - t0
        if dt >= budget:
            return round(dt / n * 1e9)


def main():
    adapter_path, out_path = sys.argv[1], sys.argv[2]
    render_path = sys.argv[3] if len(sys.argv) > 3 else None
    with open(os.path.join(HERE, "cases.json"), encoding="utf-8") as f:
        cases = json.load(f)
    t0 = time.perf_counter()
    ad = load(adapter_path, "adapter")
    import_ms = round((time.perf_counter() - t0) * 1000, 1)

    pairs = [p["key"] for p in cases["pairs"]]
    words, undefined = [], []
    for row in cases["words"]:
        res = [call(ad.attach, real_word(row), k) for k in pairs]
        (undefined if row[0] == "undefined" else words).append(res)
    cw = cases["coverage_words"]
    order = [cw["none"], cw["other"], cw["rieul"]]
    coverage = [[call(ad.attach, w, c["key"]) for w in order] for c in cases["coverage"]]
    invariant = [[call(ad.attach, w, j) for w in cases["invariant_words"]] for j in cases["invariant"]]
    irregular = [call(ad.attach, c["word"], c["pair"]) for c in cases["irregular"]]
    notation = [call(ad.raw, c["word"], c["spec"]) for c in cases["notation"]] if hasattr(ad, "raw") else None
    sentence = None
    if render_path:
        rd = load(render_path, "render")
        sentence = [call(rd.render, c["segments"]) for c in cases["sentence"]]
    perf = {"%s|%s" % (w, k): bench(ad.attach, w, k) for w, k in (("사과", "은/는"), ("Google", "은/는"), ("2024", "으로/로"))}
    raw = {"version": 2, "name": getattr(ad, "NAME", os.path.basename(adapter_path)),
           "lang": "python %d.%d.%d" % sys.version_info[:3], "import_ms": import_ms,
           "words": words, "undefined": undefined, "coverage": coverage, "invariant": invariant,
           "irregular": irregular, "notation": notation, "sentence": sentence, "perf_ns_per_op": perf}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(raw, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
