#!/usr/bin/env python3
"""조사 공통 테스트 2판 채점기.

    python3 score.py <raw.json> [--json scored.json]

1판 채점기에서 달라진 것:
- 판정은 "어느 형태를 골랐는가"만 본다. 출력이 정확히 `앞말+조사`인지는 따로 센다(입력 변형).
  조사를 끝 문장부호 앞에 끼우거나 NFD로 붙인 출력도 형태를 맞게 골랐으면 pass다.
- 의도한 거절로 보이는 예외는 refuse, 그 밖의 예외는 error로 나눈다.
- 정답률과 함께 균형 정답률(받침 없는 입력의 정답률과 받침 있는 입력의 정답률의 평균)을 낸다.
  전부 한쪽으로 찍으면 50%가 된다.
- 감싸기 불변성: 따옴표·태그·이모지 등으로 감싼 입력에서 조사가 원형과 같은지 본다.
- 문장 단위 항목을 채점한다.

판정: pass, pass_alt, fallback(두 형태를 함께 출력), refuse(의도한 거절 예외), fail(반대 형태), other, error, unsupported
"""
import json
import os
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
CATS = ["hangul", "number", "english", "kn_term", "kn_person", "kn_place", "acronym", "caps", "mixed", "hangul_mix",
        "paren", "wrap", "symbol", "script", "unicode"]
CAT_KO = {"hangul": "한글", "number": "숫자", "english": "영어 단어(1판)", "kn_term": "용례: 일반 용어",
          "kn_person": "용례: 인명", "kn_place": "용례: 지명", "acronym": "약어", "caps": "대문자 단어",
          "mixed": "영문+숫자", "hangul_mix": "한글 혼합", "paren": "괄호 병기", "wrap": "감싸기",
          "symbol": "기호 포함", "script": "한자·가나·기타", "unicode": "유니코드 형태"}
RANK = ["error", "other", "fail", "refuse", "fallback", "unsupported", "pass_alt", "pass"]
OK = ("pass", "pass_alt")
# 입력을 검사해 일부러 던지는 예외. IndexError, TypeError 같은 것은 크래시로 본다.
REFUSALS = ("NotHangleException", "NotHangulException", "AssertionError", "ValueError", "Error", "JosaError",
            "UnsupportedError")
nfc = lambda s: unicodedata.normalize("NFC", s)


def final_of(reading):
    code = ord(reading[-1]) - 0xAC00
    if not 0 <= code < 11172:
        raise ValueError("발음은 완성형 한글로 끝나야 한다: %r" % reading)
    jong = code % 28
    return "none" if jong == 0 else ("rieul" if jong == 8 else "other")


def form_for(pair, final):
    return {"none": pair["without"], "rieul": pair["rieul"], "other": pair["with"]}[final]


def fallback_patterns(pair):
    a, b = pair["with"], pair["without"]
    pats = set()
    for x, y in ((a, b), (b, a)):
        pats.update(["%s(%s)" % (x, y), "(%s)%s" % (x, y), "%s/%s" % (x, y), "[%s/%s]" % (x, y)])
    if a.endswith(b) and len(a) > len(b):
        pats.add("(%s)%s" % (a[: len(a) - len(b)], b))
    return pats


def readable(ch):
    return ch.isalnum()


def analyze(result, word, pair):
    """(조사 부분, 출력 상태). 상태: ok / nfc(정규화만 다름) / inserted(끝 기호 앞에 끼움) / altered(입력이 바뀜)"""
    R, W = nfc(result), nfc(word)
    cands = sorted(fallback_patterns(pair) | {pair["with"], pair["without"]}, key=len, reverse=True)
    if R.startswith(W):
        tail = R[len(W):]
        return tail, ("ok" if result == word + tail else "nfc")
    for f in cands:
        for k in range(len(W) - 1, -1, -1):
            if any(readable(c) for c in W[k:]):
                break
            if R == W[:k] + f + W[k:]:
                return f, "inserted"
    for f in cands:
        if R.endswith(f):
            return f, "altered"
    return R, "altered"


def judge(res, word, pair, final, alt_final):
    """(판정, 조사 부분, 출력 상태)"""
    if "e" in res:
        name = res["e"].split(":")[0]
        return ("refuse" if name in REFUSALS else "error"), None, None
    if res["v"] is None:
        return "unsupported", None, None
    tail, state = analyze(res["v"], word, pair)
    if tail == form_for(pair, final):
        return "pass", tail, state
    if alt_final and tail == form_for(pair, alt_final):
        return "pass_alt", tail, state
    if tail in fallback_patterns(pair):
        return "fallback", tail, state
    if tail in (pair["with"], pair["without"]):
        return "fail", tail, state
    return "other", tail, state


def show(res):
    if res is None:
        return "-"
    if "e" in res:
        return "⚠ " + res["e"]
    return "None" if res["v"] is None else repr(res["v"])[1:-1]


def worst(vs):
    return min(vs, key=RANK.index)


def pct(a, n):
    return 100.0 * a / n if n else 0.0


def real_word(row):
    if row[0] == "unicode" and row[4].startswith("NFD"):
        return unicodedata.normalize("NFD", row[1])
    return row[1]


def score(raw, cases):
    pairs = cases["pairs"]
    rows = [r for r in cases["words"] if r[0] != "undefined"]
    undef = [r for r in cases["words"] if r[0] == "undefined"]
    assert len(rows) == len(raw["words"]), "cases.json과 raw.json의 단어 수가 다르다"
    supported = [i for i in range(len(pairs))
                 if any(r[i].get("v") is not None or "e" in r[i] for r in raw["words"])]

    table = {c: {v: 0 for v in RANK} for c in CATS}
    cls = {c: {"none": [0, 0], "batchim": [0, 0]} for c in CATS}
    per_pair = {p["key"]: {v: 0 for v in RANK} for p in pairs}
    states = {"nfc": [], "inserted": [], "altered": []}
    scored, tails_by_word = [], {}
    for row, res in zip(rows, raw["words"]):
        cat, _, reading, alt, note, meta = row
        word = real_word(row)
        final = final_of(reading)
        alt_final = final_of(alt) if alt else None
        if alt_final == final:
            alt_final = None
        js = [judge(res[i], word, p, final, alt_final) for i, p in enumerate(pairs)]
        for p, j in zip(pairs, js):
            per_pair[p["key"]][j[0]] += 1
        wv = worst([js[i][0] for i in supported]) if supported else "unsupported"
        table[cat][wv] += 1
        k = "none" if final == "none" else "batchim"
        cls[cat][k][1] += 1
        cls[cat][k][0] += wv in OK
        for i in supported:
            if js[i][0] in OK and js[i][2] in states:
                states[js[i][2]].append(show(res[i]))
        tails = tuple(js[i][1] if js[i][0] not in ("refuse", "error") else js[i][0] for i in supported)
        tails_by_word[row[1]] = tails
        scored.append({"cat": cat, "word": row[1], "reading": reading, "verdict": wv, "meta": meta,
                       "out": [show(res[i]) for i in supported], "note": note})

    # 감싸기 불변성: 감싼 입력의 조사가 원형과 같은가 (맞고 틀리고와 무관)
    inv = {}
    for row in rows:
        meta = row[5]
        if row[0] != "wrap" or meta.get("wrapper") == "(원형)":
            continue
        same = tails_by_word[row[1]] == tails_by_word[meta["base"]]
        a = inv.setdefault(meta["wrapper"], [0, 0])
        a[0] += same
        a[1] += 1

    cw = cases["coverage_words"]
    finals = ["none", "other", "rieul"]
    cov = {"ok": [], "bad": [], "unsupported": []}
    for c, res in zip(cases["coverage"], raw["coverage"]):
        vs = [judge(r, cw[f], c, f, None)[0] for f, r in zip(finals, res)]
        if all(v == "pass" for v in vs):
            cov["ok"].append(c["key"])
        elif all(v == "unsupported" for v in vs):
            cov["unsupported"].append(c["key"])
        else:
            cov["bad"].append("%s (%s)" % (c["key"], ", ".join(show(r) for r in res)))

    iw = cases["invariant_words"]
    invar = {"ok": [], "hangul_only": [], "bad": [], "unsupported": []}
    for j, res in zip(cases["invariant"], raw["invariant"]):
        good = [r.get("v") == w + j for w, r in zip(iw, res)]
        if all(good):
            invar["ok"].append(j)
        elif all("e" not in r and r["v"] is None for r in res):
            invar["unsupported"].append(j)
        elif all(good[:3]):
            invar["hangul_only"].append("%s (%s)" % (j, ", ".join(show(r) for r in res[3:])))
        else:
            invar["bad"].append("%s (%s)" % (j, ", ".join(show(r) for r in res)))

    irr = []
    for c, r in zip(cases["irregular"], raw["irregular"]):
        got = r.get("v")
        irr.append({"word": c["word"], "out": show(r),
                    "kind": "불규칙형" if got == c["expect"] else ("규칙형" if got == c["regular"] else "기타")})

    nota = None
    if raw.get("notation") is not None:
        nota = [{"word": c["word"], "spec": c["spec"], "out": show(r), "ok": r.get("v") == c["expect"]}
                for c, r in zip(cases["notation"], raw["notation"])]

    sent = None
    if raw.get("sentence") is not None:
        sent = []
        for c, r in zip(cases["sentence"], raw["sentence"]):
            got = r.get("v")
            ok = got is not None and nfc(got) == nfc(c["expect"])
            sent.append({"id": c["id"], "kind": c["kind"], "ok": ok, "own": ok, "group": c.get("group"),
                         "out": show(r), "expect": c["expect"], "note": c["note"]})
        # 같은 group은 전부 맞아야 맞은 것으로 센다
        groups = {}
        for x in sent:
            if x["group"] is not None:
                groups.setdefault(x["group"], []).append(x)
        for xs in groups.values():
            allok = all(x["own"] for x in xs)
            for x in xs:
                x["ok"] = allok

    tot = {v: sum(table[c][v] for c in CATS) for v in RANK}
    n = sum(tot.values())
    cn = [sum(cls[c]["none"][i] for c in CATS) for i in (0, 1)]
    cb = [sum(cls[c]["batchim"][i] for c in CATS) for i in (0, 1)]
    return {
        "name": raw["name"], "lang": raw["lang"], "import_ms": raw.get("import_ms"),
        "perf_ns_per_op": raw.get("perf_ns_per_op") or {}, "llm": raw.get("llm"),
        "unsupported_core_pairs": [p["key"] for i, p in enumerate(pairs) if i not in supported],
        "n": n, "total": tot, "accuracy": pct(tot["pass"] + tot["pass_alt"], n),
        "acc_none": pct(*cn), "acc_batchim": pct(*cb), "balanced": (pct(*cn) + pct(*cb)) / 2,
        "by_category": table, "by_class": cls, "by_pair": per_pair,
        "output_state": {k: len(v) for k, v in states.items()}, "output_state_examples": {k: v[:6] for k, v in states.items()},
        "wrap_invariance": inv, "coverage": cov, "invariant": invar, "irregular": irr, "notation": nota,
        "sentence": sent, "words": scored,
        "undefined": [{"word": row[1], "note": row[4], "out": [show(r) for r in res]} for row, res in zip(undef, raw["undefined"])],
    }


def render(s, cases):
    out = []
    w = out.append
    pairs = cases["pairs"]
    w("## 공통 테스트 2판 결과: %s" % s["name"])
    w("")
    w("- 런타임: %s, 임포트 %s ms" % (s["lang"], s["import_ms"]))
    w("- 호출당 시간(ns): " + ", ".join("%s → %s" % (k.replace("|", " + "), v) for k, v in s["perf_ns_per_op"].items()))
    w("- 기본 5쌍 중 미지원: %s" % (", ".join(s["unsupported_core_pairs"]) or "없음"))
    t = s["total"]
    w("- 정답률 %.1f%% (%d/%d), **균형 정답률 %.1f%%** (받침 없는 입력 %.1f%%, 받침 있는 입력 %.1f%%)" % (
        s["accuracy"], t["pass"] + t["pass_alt"], s["n"], s["balanced"], s["acc_none"], s["acc_batchim"]))
    w("- 틀림 %d (fail %d, other %d), 고르지 않음 %d (fallback %d, refuse %d), error %d" % (
        t["fail"] + t["other"], t["fail"], t["other"], t["fallback"] + t["refuse"], t["fallback"], t["refuse"], t["error"]))
    w("")
    w("### 입력 유형별")
    w("")
    w("| 유형 | 수 | 맞음 | fallback | refuse | fail | other | error | 정답률 | 받침 없는 입력 | 받침 있는 입력 |")
    w("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for c in CATS:
        x = s["by_category"][c]
        n = sum(x.values())
        k = s["by_class"][c]
        w("| %s | %d | %d | %d | %d | %d | %d | %d | %.0f%% | %s | %s |" % (
            CAT_KO[c], n, x["pass"] + x["pass_alt"], x["fallback"], x["refuse"], x["fail"], x["other"], x["error"],
            pct(x["pass"] + x["pass_alt"], n),
            "%d/%d" % tuple(k["none"]), "%d/%d" % tuple(k["batchim"])))
    w("")
    w("### 조사 쌍별")
    w("")
    w("| 조사 | pass | pass_alt | fallback | refuse | fail | other | error | unsupported |")
    w("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for p in pairs:
        x = s["by_pair"][p["key"]]
        w("| %s | %d | %d | %d | %d | %d | %d | %d | %d |" % (
            p["key"], x["pass"], x["pass_alt"], x["fallback"], x["refuse"], x["fail"], x["other"], x["error"], x["unsupported"]))
    w("")
    w("### 감싸기 불변성 (감싼 입력의 조사가 원형과 같은 앞말 수 / 5)")
    w("")
    inv = s["wrap_invariance"]
    a = sum(v[0] for v in inv.values())
    b = sum(v[1] for v in inv.values())
    w("전체 %d/%d (%.0f%%). 깨지는 방식: %s" % (a, b, pct(a, b), ", ".join("%s %d/%d" % (k, v[0], v[1]) for k, v in inv.items() if v[0] < v[1]) or "없음"))
    w("")
    st = s["output_state"]
    w("### 출력 상태 (형태는 맞게 골랐지만 출력이 `앞말+조사`와 다른 호출 수)")
    w("")
    w("- 조사를 끝 기호 앞에 끼움: %d %s" % (st["inserted"], s["output_state_examples"]["inserted"][:4] or ""))
    w("- 입력을 바꿈(공백 제거 등): %d %s" % (st["altered"], s["output_state_examples"]["altered"][:4] or ""))
    w("- 정규화만 다름(NFD 등): %d" % st["nfc"])
    w("")
    cov, iv = s["coverage"], s["invariant"]
    w("### 조사 종류 지원 범위 (%d/%d)" % (len(cov["ok"]), len(cases["coverage"])))
    w("")
    w("- 맞음: %s" % (", ".join(cov["ok"]) or "없음"))
    w("- 틀림: %s" % ("; ".join(cov["bad"]) or "없음"))
    w("- 미지원: %s" % (", ".join(cov["unsupported"]) or "없음"))
    w("")
    w("### 형태가 바뀌지 않는 조사 (%d/%d, 앞말 %s)" % (len(iv["ok"]), len(cases["invariant"]), ", ".join(cases["invariant_words"])))
    w("")
    w("- 모든 앞말에 그대로 붙임: %s" % (", ".join(iv["ok"]) or "없음"))
    w("- 한글 앞말에서만 됨: %s" % ("; ".join(iv["hangul_only"]) or "없음"))
    w("- 잘못 처리: %s" % ("; ".join(iv["bad"]) or "없음"))
    w("- 미지원: %s" % (", ".join(iv["unsupported"]) or "없음"))
    w("")
    w("### 대명사 불규칙")
    w("")
    for x in s["irregular"]:
        w("- %s + 이/가 → %s (%s)" % (x["word"], x["out"], x["kind"]))
    w("")
    w("### 조사 표기 방식")
    w("")
    if s["notation"] is None:
        w("어댑터에 `raw`가 없어 검사하지 않음")
    else:
        ok = sum(x["ok"] for x in s["notation"])
        w("%d/%d. 통과: %s" % (ok, len(s["notation"]), ", ".join("`%s`(%s)" % (x["spec"], x["word"]) for x in s["notation"] if x["ok"]) or "없음"))
        w("")
        w("실패: %s" % ("; ".join("`%s`+%s → %s" % (x["spec"], x["word"], x["out"]) for x in s["notation"] if not x["ok"]) or "없음"))
    w("")
    w("### 문장 단위")
    w("")
    if s["sentence"] is None:
        w("render 어댑터가 없어 검사하지 않음")
    else:
        kinds = []
        for x in s["sentence"]:
            if x["kind"] not in kinds:
                kinds.append(x["kind"])
        w("%d/%d. " % (sum(x["ok"] for x in s["sentence"]), len(s["sentence"])) + ", ".join(
            "%s %d/%d" % (k, sum(x["ok"] for x in s["sentence"] if x["kind"] == k), sum(1 for x in s["sentence"] if x["kind"] == k)) for k in kinds))
        w("")
        w("| 종류 | 기대 | 출력 | 메모 |")
        w("|---|---|---|---|")
        for x in s["sentence"]:
            if not x["own"]:
                w("| %s | `%s` | %s | %s |" % (x["kind"], repr(x["expect"])[1:-1], x["out"].replace("|", "\\|"), x["note"]))
        w("")
        w("짝으로 묶인 항목은 둘 다 맞아야 점수에 들어간다. 위 표는 그 자체로 틀린 항목만 적었다.")
    w("")
    probs = [x for x in s["words"] if x["verdict"] not in OK]
    w("### 틀리거나 고르지 못한 입력 (%d개)" % len(probs))
    w("")
    w("| 유형 | 입력 | 기대 발음 | 판정 | 출력 |")
    w("|---|---|---|---|---|")
    for x in probs:
        w("| %s | `%s` | %s | %s | %s |" % (CAT_KO[x["cat"]], repr(x["word"])[1:-1].replace("|", "\\|"), x["reading"],
                                        x["verdict"], ", ".join(x["out"]).replace("|", "\\|")))
    w("")
    w("### 정답이 없는 입력에서의 동작")
    w("")
    w("| 입력 | 메모 | 출력 |")
    w("|---|---|---|")
    for x in s["undefined"]:
        w("| `%s` | %s | %s |" % (repr(x["word"])[1:-1], x["note"], ", ".join(x["out"]).replace("|", "\\|")))
    return "\n".join(out)


def main():
    raw_path = sys.argv[1]
    json_out = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
    with open(os.path.join(HERE, "cases.json"), encoding="utf-8") as f:
        cases = json.load(f)
    with open(raw_path, encoding="utf-8") as f:
        raw = json.load(f)
    s = score(raw, cases)
    print(render(s, cases))
    if json_out:
        with open(json_out, "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
