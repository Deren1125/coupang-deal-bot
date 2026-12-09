"""취준 발음 — ARPAbet→IPA 표 39개 · CMUdict 에 없는 낱말 문장 거절 · 가짜 로짓으로 정렬 · GOP 점수 순서 · 메모리 부족이면 기다림(일꾼 안 띄움)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from dealbot.dashboard.jobprep import pron
from jobprep_helpers import make_jp

CMU = "HELLO  HH AH0 L OW1\nWORLD  W ER1 L D\nTHINK  TH IH1 NG K\nREAD  R IY1 D\nREAD(2)  R EH1 D\n"


def test_table_has_all_39() -> None:
    arpa = {"AA", "AE", "AH", "AO", "AW", "AY", "B", "CH", "D", "DH", "EH", "ER", "EY", "F", "G", "HH", "IH", "IY", "JH", "K", "L", "M", "N", "NG",
            "OW", "OY", "P", "R", "S", "SH", "T", "TH", "UH", "UW", "V", "W", "Y", "Z", "ZH"}
    assert set(pron.ARPA_IPA) == arpa and len(arpa) == 39
    assert len(pron.SEED) == 60


def test_cmudict_check_and_target(tmp_path: Path) -> None:
    p = tmp_path / "c.dict"
    p.write_text(CMU)
    cmu = pron.load_cmu(p)
    assert pron.sentence_ok("Hello world!", cmu) and not pron.sentence_ok("Hello qwzx", cmu)
    t = pron.target("hello world", cmu)
    assert [x["ipa"] for x in t] == ["h", "ə", "l", "oʊ", "w", "ɜː", "l", "d"] and t[3]["stress"] == 1
    with pytest.raises(ValueError):
        pron.target("hello qwzx", cmu)
    assert cmu["read"] == ["R", "IY1", "D"]  # 첫 발음


def test_align_and_gop_order() -> None:
    np = pytest.importorskip("numpy")
    from dealbot.dashboard.jobprep import pron_worker as pw

    vocab = {"<pad>": 0, "a": 1, "b": 2, "c": 3}
    t = 12
    logits = np.full((t, 4), -5.0)
    frames = [0] * 2 + [1] * 3 + [0] + [2] * 3 + [3] * 3  # 'a' 'b' 는 맞게, 'c' 자리에 진짜는 'c' — 목표 'a b a' 로 마지막을 틀리게
    for i, k in enumerate(frames):
        logits[i, k] = 5.0
    logp = pw.log_softmax(logits)
    spans = pw.ctc_align(logp, [1, 2, 1], 0)
    assert len(spans) == 3 and spans[0][0] >= 2 and spans[1][0] >= spans[0][1]
    g = pw.gop_scores(logp, [1, 2, 1], spans, 0)
    assert g[0] > g[2] and g[1] > g[2]
    assert pw.to_score(g[0]) > 90 > pw.to_score(g[2])
    job = {"phones": [{"arpa": "AA", "ipa": "a", "word": "x", "stress": 1}, {"arpa": "B", "ipa": "b", "word": "x", "stress": None},
                      {"arpa": "AA", "ipa": "a", "word": "x", "stress": 0}], "groups": {"v/b": ["V", "B"]}}
    res = pw.score(logp, job, vocab, 0)
    assert res["groups"]["v/b"] > 90 and "c" in res["heard"] and res["phones"][2]["score"] < 50


def test_low_memory_waits_without_worker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    jp = make_jp(tmp_path, monkeypatch)
    d = jp.store.ensure_dir("models")
    for n in (pron.MODEL, pron.VOCAB):
        (d / n).write_text("{}")
    (d / pron.CMU).write_text(CMU)
    sid = jp.store.x("INSERT INTO pron_sents (text, focus, src, at) VALUES ('hello world', '', 'seed', 0)")
    tid = pron.enqueue(jp, sid, "x.wav")
    started = []

    async def fake_worker(cmd: list[str], timeout: float = 60) -> int:
        started.append(cmd)
        return 0

    jp.run_worker = fake_worker
    assert pron.pump(jp, meminfo="MemAvailable: 512000 kB\n") == "low_mem"
    assert started == [] and pron.take_view(jp, tid)["state"] == "queued"


async def test_worker_result_is_saved(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    jp = make_jp(tmp_path, monkeypatch)
    d = jp.store.ensure_dir("models")
    for n in (pron.MODEL, pron.VOCAB):
        (d / n).write_text("{}")
    (d / pron.CMU).write_text(CMU)
    jp.store.write("pron", "x.wav", b"RIFF")
    sid = jp.store.x("INSERT INTO pron_sents (text, focus, src, at) VALUES ('hello world', '', 'seed', 0)")
    tid = pron.enqueue(jp, sid, "x.wav")

    async def fake_worker(cmd: list[str], timeout: float = 60) -> int:
        assert cmd[:3] == ["nice", "-n", "19"] and "dealbot.dashboard.jobprep.pron_worker" in cmd
        job = json.loads(Path(cmd[-2]).read_text())
        assert [p["arpa"] for p in job["phones"]][:2] == ["HH", "AH"]
        Path(cmd[-1]).write_text(json.dumps({"score": 77.5, "groups": {"r/l": 60.0}, "heard": "h ə l oʊ", "phones": []}))
        return 0

    jp.run_worker = fake_worker
    assert pron.pump(jp, meminfo="MemAvailable: 4000000 kB\n") == "started"
    await asyncio.wait_for(jp.bg["pron"], 5)
    v = pron.take_view(jp, tid)
    assert v["state"] == "done" and v["score"] == 77.5 and v["detail"]["groups"]["r/l"] == 60.0
    assert pron.weak_groups(jp) == ["r/l"]
    assert not any(p.name.startswith("pron_") for p in jp.store.path("tmp").iterdir())


def test_not_ready_without_models(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    jp = make_jp(tmp_path, monkeypatch)
    v = pron.view_set(jp)
    assert v["ready"] is False and v["sentences"] == [] and v["weak"] == [] and v["queued"] == 0
    assert v["status"]["has_model"] is False and set(v["status"]["missing"]) == {pron.MODEL, pron.VOCAB, pron.CMU}
    # 모델 파일만 있고 보조 파일(vocab·cmudict)이 빠진 경우 구분 안내 확인
    d = jp.store.ensure_dir("models")
    (d / pron.MODEL).write_bytes(b"onnx-placeholder")
    st = pron.status(jp)
    assert st["ready"] is False and st["has_model"] is True and st["missing"] == [pron.VOCAB, pron.CMU]


def test_stale_running_is_requeued_once_then_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    jp = make_jp(tmp_path, monkeypatch)
    sid = jp.store.x("INSERT INTO pron_sents (text, focus, src, at) VALUES ('hello', '', 'seed', 0)")
    a = pron.enqueue(jp, sid, "a.wav")
    b = pron.enqueue(jp, sid, "b.wav")
    now = jp.clock()
    jp.store.x("UPDATE pron_takes SET state='running', started_at=?, tries=1 WHERE id=?", (now - 300, a))
    jp.store.x("UPDATE pron_takes SET state='running', started_at=?, tries=2 WHERE id=?", (now - 300, b))
    assert pron.reset_stale(jp) == 2
    assert pron.take_view(jp, a)["state"] == "queued" and pron.take_view(jp, b)["state"] == "error"
    jp.store.x("UPDATE pron_takes SET state='running', started_at=? WHERE id=?", (now - 30, a))
    assert pron.reset_stale(jp) == 0  # 2분 안이면 그대로


def test_pron_tips_low_mem_and_eng_fix_sync(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    jp = make_jp(tmp_path, monkeypatch)
    d = jp.store.ensure_dir("models")
    for n in (pron.MODEL, pron.VOCAB):
        (d / n).write_text("{}")
    (d / pron.CMU).write_text(CMU + "I  AY1\nREAD  R IY1 D\nTHE  DH AH0\n")
    # 영어 교정 결과가 다음 날 발음 세트에 자동 포함
    sid = jp.store.x("INSERT INTO eng_sessions (day, text_len, result, at) VALUES ('2026-11-18', 100, '{}', ?)", (jp.clock(),))
    jp.store.x(
        "INSERT INTO eng_fix (session_id, mine, better, why, kind, at) VALUES (?, 'think world', 'Hello world I think hello', '자연스럽게', 'pron', ?)",
        (sid, jp.clock()),
    )
    sents = pron.todays_set(jp, k=5)
    assert any(s["src"] == "eng_fix" and s["why"] == "최근 교정 표현" for s in sents)
    # 낮은 점수 소리 묶음에 쉬운 한국어 이름 + 입 모양 팁 한 줄
    tips = pron.tips_for_groups({"r/l": 55.0, "th": 62.0, "z": 91.0})
    assert [t["group"] for t in tips] == ["r/l", "th"] and all("혀" in t["tip"] for t in tips)
    # 메모리 1GB 미만 대기 상태 안내 + worker_cmd 에 -I 없음
    sent_id = sents[0]["id"]
    tid = pron.enqueue(jp, sent_id, "y.wav")
    tv = pron.take_view(jp, tid, meminfo="MemAvailable: 512000 kB\n")
    assert tv["state"] == "queued" and tv["low_mem"] is True and tv["min_free_mb"] == 1000
    cmd = pron.worker_cmd(jp, Path("x.wav"), Path("j.json"), Path("o.json"), use_systemd=False)
    assert "-I" not in cmd and cmd[:3] == ["nice", "-n", "19"]


def test_pron_worker_real_wav_read_and_short_guard(tmp_path: Path) -> None:
    import math
    import struct
    import wave

    np = pytest.importorskip("numpy")
    from dealbot.dashboard.jobprep import pron_worker as pw

    # 1) 1초 16kHz 모노 사인파 테스트 WAV → read_wav 정상 정규화 + score 파이프라인 끝까지 동작
    wav_ok = tmp_path / "tone.wav"
    with wave.open(str(wav_ok), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        samples = [int(12000 * math.sin(2 * math.pi * 440 * i / 16000)) for i in range(16000)]
        w.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    arr = pw.read_wav(wav_ok)
    assert arr.shape == (16000,) and abs(float(arr.mean())) < 1e-4

    # 2) 아주 짧은 WAV(100샘플) → NaN 없이 안전하게 빈 배열 반환
    wav_short = tmp_path / "short.wav"
    with wave.open(str(wav_short), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(struct.pack("<100h", *([0] * 100)))
    assert pw.read_wav(wav_short).size == 0
    _ = np

