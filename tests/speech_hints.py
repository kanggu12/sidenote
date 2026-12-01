"""What the speech model is given and which one runs: the hint lists by language, Extra terms in front of them, the 223 tokens
Whisper keeps, the Speech model choice and what happens when a model cannot be had. A stand-in for WhisperModel records what
each decode was given, so no model is loaded. And what the engines are told about what was heard: the rule on stories, one
language for a spoken problem, and no emoji in the local model's headings.

    SIDENOTE_ANALYZER=mock .venv/bin/python tests/speech_hints.py
"""
import asyncio
import logging
import os
import sys
import tempfile
import time
import types
from pathlib import Path

os.environ.update(SIDENOTE_ANALYZER="mock", SIDENOTE_TRANSCRIBER="null", SIDENOTE_RUNNER_URL="", SIDENOTE_SEARCH_URL="",
                  SIDENOTE_LOG_DIR=tempfile.mkdtemp(prefix="sidenote-hints-"), SIDENOTE_STALL_WARN_SEC="0", SIDENOTE_STALL_EXIT_SEC="0")
os.environ.pop("SIDENOTE_WHISPER_HINT", None)
os.environ.pop("SIDENOTE_WHISPER_MODEL", None)
ROOT = Path(__file__).resolve().parent.parent   # the repository: this file is in tests/
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from server import app as A                     # noqa: E402
from server import transcriber as tr            # noqa: E402
from server.config import CONFIG, WHISPER_HINTS, Config   # noqa: E402
from server.settings import SETTINGS, WORD_MAX, WORDS_MAX   # noqa: E402

SETTINGS.path = None   # nothing written beside the logs
PASS, FAIL = [], []
PCM = b"\0\0" * 16000   # a second of sound: what it says is the stand-in's


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print(f"  {'ok' if ok else 'FAIL'} {name}" + (f": {str(detail)[:300]}" if detail != "" and not ok else ""))


class Tokens:
    """Whisper's tokenizer as far as the transcriber asks of it: here a word or a mark is a token."""

    def encode(self, text, add_special_tokens=False):
        return types.SimpleNamespace(ids=text.replace(",", " ,").split())


class Info:
    def __init__(self, language):
        self.language = language
        self.all_language_probs = [(language, 0.9)]


class Model:
    """A stand-in for WhisperModel: `said` is the language each detection comes back with, and each call is recorded."""

    def __init__(self):
        self.said = "ko"
        self.calls = []            # (the language asked for, the prompt given)
        self.hf_tokenizer = Tokens()

    def transcribe(self, audio, language=None, vad_filter=True, initial_prompt=None, **how):
        self.calls.append((language, initial_prompt))
        lang = language or self.said
        return iter([types.SimpleNamespace(text=f"<{lang}>")]), Info(lang)

    def detect_language(self, audio=None, vad_filter=False, **how):
        self.calls.append(("detect", None))
        return self.said, 0.9, [(self.said, 0.9)]


def make(language="auto", hint=None):
    t = tr.FasterWhisperTranscriber.__new__(tr.FasterWhisperTranscriber)
    t._np = np
    t._language = language
    t._vote = {x: 0.0 for x in tr.LANGS}
    t.voted, t.last_language = "", ""
    t.hints = tr.hint_words(WHISPER_HINTS if hint is None else hint)
    t.extra, t._prompts = [], {}
    t._model = Model()
    return t


print("[the lists, one a language]")
check("each speech language has its own list", set(WHISPER_HINTS) == set(tr.LANGS) and all(WHISPER_HINTS.values()))
check("the default hint is the lists", Config().whisper_hint == WHISPER_HINTS)
os.environ["SIDENOTE_WHISPER_HINT"] = "only these words."
check("SIDENOTE_WHISPER_HINT gives one text for both instead", tr.hint_words(Config().whisper_hint) == {"ko": "only these words.", "en": "only these words."})
os.environ["SIDENOTE_WHISPER_HINT"] = ""
check("...and empty turns it off", tr.hint_words(Config().whisper_hint) == {})
os.environ.pop("SIDENOTE_WHISPER_HINT")
hangul = lambda s: any("가" <= c <= "힣" for c in s)   # noqa: E731
check("the Korean list keeps the words Korean speech says in Hangul", hangul(WHISPER_HINTS["ko"]))
check("the English list is in the letters English speech is written in", not hangul(WHISPER_HINTS["en"]))
for lang, text in WHISPER_HINTS.items():
    check(f"the {lang} list holds no word twice", len({w.strip() for w in text.rstrip('.').split(',')}) == len(text.rstrip('.').split(',')), text)

print("[chosen by the language of the decode]")
t = make("ko")
t.transcribe(PCM, 16000)
check("speech pinned to Korean gets the Korean list", t._model.calls == [("ko", WHISPER_HINTS["ko"])], t._model.calls)
t = make("en")
t.transcribe(PCM, 16000)
check("speech pinned to English gets the English list", t._model.calls == [("en", WHISPER_HINTS["en"])], t._model.calls)
t = make("auto")
t.last_language = "en"
t._model.said = "en"
t.transcribe(PCM, 16000)
check("on auto, English after English is decoded once, with the English list", t._model.calls == [(None, WHISPER_HINTS["en"])], t._model.calls)
t = make("auto")
t.last_language = "ko"
t._model.said = "en"
t.transcribe(PCM, 16000)
check("on auto, English after Korean is asked again with the English list, so what is decoded has the right words",
      [c for c in t._model.calls][-1] == ("en", WHISPER_HINTS["en"]) and len(t._model.calls) == 2, t._model.calls)
check("...and the language it was heard in is kept", t.last_language == "en", t.last_language)
t = make("auto")
t.last_language = "en"
t._model.said = "ko"
t.transcribe(PCM, 16000)
check("and Korean after English with the Korean list", t._model.calls[-1] == ("ko", WHISPER_HINTS["ko"]) and len(t._model.calls) == 2, t._model.calls)
t = make("auto", "one text for both.")
t.last_language = "ko"
t._model.said = "en"
t.transcribe(PCM, 16000)
check("one text for both needs no second call for its sake", t._model.calls == [(None, "one text for both.")], t._model.calls)
t = make("en", "")
t.transcribe(PCM, 16000)
check("no hint, no prompt", t._model.calls == [("en", None)], t._model.calls)

print("[Extra terms]")
t = make("en")
t.set_hints(WHISPER_HINTS, ["Zabbix", " Open OnDemand "])
t.transcribe(PCM, 16000)
check("the person's words go in front of the list", t._model.calls[-1][1].startswith("Zabbix, Open OnDemand, " + WHISPER_HINTS["en"].split(",")[0]), t._model.calls[-1][1][:60])
check("...once each, the list's words still there", t.prompt("en").count("Zabbix") == 1 and "kubectl" in t.prompt("en"), t.prompt("en")[:80])
t.set_hints(WHISPER_HINTS, ["vLLM", "Jira"])
check("...and a word of theirs the list has too said once, where they put it", t.prompt("en").count("vLLM") == 1
      and t.prompt("en").startswith("vLLM, Jira, "), t.prompt("en")[:60])
t.set_hints(None, ["Zabbix"])
check("with the hints off, the person's words alone", t.prompt("en") == "Zabbix." and t.prompt("ko") == "Zabbix.", t.prompt("en"))
t.set_hints(None, [])
check("with neither, nothing", t.prompt("en") is None)
t.set_hints(WHISPER_HINTS, ["Zabbix"])
first = t.prompt("ko")
t.set_hints(WHISPER_HINTS, ["Jira"])
check("a change is what the next decode gets", t.prompt("ko").startswith("Jira,") and first.startswith("Zabbix,"), t.prompt("ko")[:40])

print("[the 223 tokens Whisper keeps]")
check("the limit is half of Whisper's context, less one", tr.PROMPT_TOKENS == 223)
long_list = {"en": ", ".join(f"word{i}" for i in range(400)) + ".", "ko": "하나, 둘."}
t = make("en", long_list)
said = []


class Said(logging.Handler):
    def emit(self, record):
        said.append(record.getMessage())


logging.getLogger("sidenote.transcriber").addHandler(Said())
t.set_hints(long_list, ["mine1", "mine2"])
p = t.prompt("en")
check("a list past the limit is cut to it", t._tokens(p) <= tr.PROMPT_TOKENS, t._tokens(p))
# The list ends on the words Whisper most often gets wrong (config.py), so its first words are the ones that go
check("...from its front: the person's words and the list's last words stay", p.startswith("mine1, mine2, word")
      and "word0," not in p and p.endswith("word399."), [p[:40], p[-20:]])
check("...each word whole, ended as a sentence", p.endswith(".") and all(w.strip() for w in p.rstrip(".").split(",")), p[-20:])
check("nothing is said while the person's words all fit", not said, said)
many = [f"mine{i}" for i in range(300)]
t.set_hints(long_list, many)
p = t.prompt("en")
check("the person's own words alone past the limit: their last go", p.startswith("mine0, mine1,") and t._tokens(p) <= tr.PROMPT_TOKENS and "word0" not in p, p[:30])
check("...and the log says so, once", sum("extra terms fit" in x for x in said) == 1, said)
t.prompt("en")
check("...not at every decode", sum("extra terms fit" in x for x in said) == 1, said)
del t.__dict__["_model"]
check("with no tokenizer a character counts as a token: never more than Whisper keeps", t._tokens("abc") == 3)

print("[the setting]")
item = SETTINGS.defs["speech_terms"]
check("Extra terms is a box of free words in the Speech section, empty by default", (item.kind, item.section, item.default) == ("words", "speech", []))
ok, why = SETTINGS.set("speech_terms", ["  Zabbix ", "", "Jira"])
check("trimmed, with the empty ones gone", ok and SETTINGS.get("speech_terms") == ["Zabbix", "Jira"], SETTINGS.get("speech_terms"))
ok, why = SETTINGS.set("speech_terms", ["x" * (WORD_MAX + 1)])
check("a word past the limit is refused, and the limits are said", not ok and str(WORD_MAX) in why, why)
ok, why = SETTINGS.set("speech_terms", [f"w{i}" for i in range(WORDS_MAX + 1)])
check("too many words are refused", not ok and str(WORDS_MAX) in why, why)
ok, _ = SETTINGS.set("speech_terms", [])


async def apply(key, value):
    """Through the panel's own way in: what a change from the panel does."""
    ok, _ = await A.apply_setting(APP, key, value)
    return ok


BROADCAST = []
A.broadcast = lambda msg: (BROADCAST.append(msg), asyncio.sleep(0))[1]
APP = types.SimpleNamespace(state=types.SimpleNamespace(transcriber=None, transcribe_worker=None))


def model_in_use():
    """The model the transcriber in use runs, None for one without (a NullTranscriber): a fault leaves one there, and a check reads None."""
    return getattr(APP.state.transcriber, "model_size", None)


class Stand:
    """A transcriber as apply_setting and the swap see it."""

    available = True
    language = "auto"

    def __init__(self, model="small"):
        self.model_size = model
        self.given = None

    def set_hints(self, hint, extra=()):
        self.given = (hint, list(extra))


async def settings_act_at_once():
    APP.state.transcriber = Stand()
    await apply("speech_terms", ["Zabbix"])
    check("a change of Extra terms reaches the transcriber at once", APP.state.transcriber.given == (CONFIG.whisper_hint, ["Zabbix"]), APP.state.transcriber.given)
    await apply("whisper_hint", False)
    check("switching the hints off leaves the person's words", APP.state.transcriber.given == (None, ["Zabbix"]), APP.state.transcriber.given)
    await apply("whisper_hint", True)
    check("and on again brings the lists back", APP.state.transcriber.given == (CONFIG.whisper_hint, ["Zabbix"]), APP.state.transcriber.given)
    await apply("speech_terms", [])


async def model_choice():
    print("[the speech model]")
    item = SETTINGS.defs["whisper_model"]
    check("a choice of the Speech section, large-v3-turbo by default (note 129), small and medium beside it",
          item.kind == "choice" and item.section == "speech" and item.default == "large-v3-turbo"
          and [o[0] for o in item.options] == ["small", "medium", "large-v3-turbo"], [item.default, item.options])
    help_words = next(i for i in SETTINGS.meta()["items"] if i["key"] == "whisper_model")
    check("what each costs is in the line for the choice", all(any(c.isdigit() for c in help_words["opt_help"][k])
                                                               for k in ("small", "medium", "large-v3-turbo")), help_words["opt_help"])
    ok, _ = SETTINGS.set("whisper_model", "tiny-nonsense")
    check("a model not offered is refused", not ok and SETTINGS.get("whisper_model") == "large-v3-turbo")
    was = A.CONFIG.whisper_model
    A.CONFIG.whisper_model = "base"
    offered = [o[0] for o in SETTINGS.options("whisper_model")]
    A.CONFIG.whisper_model = was
    check("the one the environment names is offered too", "base" in offered, offered)
    cfg = Config()
    asked = []

    class Fake:
        available = True

        def __init__(self, model, *a, **k):
            asked.append(model)
    real = tr.FasterWhisperTranscriber
    tr.FasterWhisperTranscriber = Fake
    cfg.transcriber, cfg.audio_enabled, cfg.whisper_model = "auto", True, "small"
    tr.make_transcriber(cfg)
    tr.make_transcriber(cfg, "medium")
    tr.FasterWhisperTranscriber = real
    check("the transcriber is made with the model named, else the environment's", asked == ["small", "medium"], asked)
    # The live line is read every two seconds, a sentence once: a model heavier than small for the sentences reads the live
    # line with small (SIDENOTE_WHISPER_LIVE_MODEL), and one no heavier is one model for both
    lc = Config()
    check("the live line's model is small by default", lc.whisper_live_model == "small", lc.whisper_live_model)
    picks = {m: tr.live_model(lc, m) for m in ("large-v3-turbo", "large-v3", "medium", "small", "base", "/models/my-whisper")}
    check("...beside a heavier one: large-v3-turbo, large-v3 and medium read it with small; small, base and a folder alone",
          picks == {"large-v3-turbo": "small", "large-v3": "small", "medium": "small", "small": "small", "base": "base",
                    "/models/my-whisper": "/models/my-whisper"}, picks)
    lc.whisper_live_model = ""
    check("...and with none named, the one model reads both", tr.live_model(lc, "large-v3-turbo") == "large-v3-turbo")
    lc.whisper_live_model = "small"
    made = []

    class Two:
        available = True

        def __init__(self, model, compute, lang, hint, threads, live="", **k):
            made.append((model, live))
    tr.FasterWhisperTranscriber = Two
    lc.transcriber, lc.audio_enabled = "auto", True
    tr.make_transcriber(lc, "large-v3-turbo")
    tr.make_transcriber(lc, "small")
    tr.FasterWhisperTranscriber = real
    check("...which is what the transcriber is made with", made == [("large-v3-turbo", "small"), ("small", "small")], made)
    # read with the one it is for: the live line with the live line's model, a sentence with the sentence model
    t2 = make("ko")
    t2._live_model = Model()
    t2.transcribe_live(PCM, 16000)
    t2.transcribe(PCM, 16000)
    check("the live line is read with the live line's model, a sentence with the sentence model",
          len(t2._live_model.calls) == 1 and len(t2._model.calls) == 1, [t2._live_model.calls, t2._model.calls])
    # On auto the sentence model would read the sound twice to tell its language: the live line's model tells it, and the
    # sentence model is asked once, in that language, with that language's list (note 129)
    t3 = make("auto")
    t3._live_model = Model()
    t3._live_model.said = "en"
    t3.transcribe(PCM, 16000)
    check("on auto the live line's model tells a sentence's language, and the sentence model reads it once, in it",
          t3._live_model.calls == [("detect", None)] and t3._model.calls == [("en", WHISPER_HINTS["en"])] and t3.last_language == "en",
          [t3._live_model.calls, t3._model.calls])
    t3._live_model.said = "ko"
    t3._model.calls.clear()
    t3._live_model.calls.clear()
    t3.transcribe(PCM, 16000)
    check("...Korean the same", t3._model.calls == [("ko", WHISPER_HINTS["ko"])], t3._model.calls)

    class Deaf(Model):
        def detect_language(self, *a, **k):
            raise RuntimeError("no speech")
    t4 = make("auto")
    t4._live_model = Deaf()
    t4.transcribe(PCM, 16000)
    check("...and one that cannot tell leaves it to the sentence model, as with one model", t4._model.calls[0][0] is None,
          t4._model.calls)

    # The download of a model not there yet, outside the lock the model in use and every agent's process wait on
    import faster_whisper
    from server import forksafe
    during = {}

    class Built:
        hf_tokenizer = Tokens()

        def __init__(self, where, **k):
            during["built_from"] = where
            during["locked_building"] = forksafe.native_work().locked()

    def fetch(name):
        during["locked_fetching"] = forksafe.native_work().locked()
        return "/somewhere/fetched"
    real_built, real_fetch = faster_whisper.WhisperModel, faster_whisper.download_model
    faster_whisper.WhisperModel, faster_whisper.download_model = Built, fetch
    try:
        tr.FasterWhisperTranscriber("medium", "int8", "auto", "", 4)
    finally:
        faster_whisper.WhisperModel, faster_whisper.download_model = real_built, real_fetch
    check("a model not there yet is fetched outside the lock: the one in use goes on hearing", during.get("locked_fetching") is False, during)
    check("...and built under it, from where it was fetched to", during.get("locked_building") is True and during.get("built_from") == "/somewhere/fetched", during)

    # chosen in the panel: it loads beside the one in use, which goes on until it is ready
    old = Stand("small")
    APP.state.transcriber = old
    APP.state.transcribe_worker = asyncio.create_task(asyncio.sleep(60))
    release = asyncio.Event()
    made = []

    def maker(cfg, model="", *a, **k):
        made.append(model)
        return Stand(model)
    real_make = A.make_transcriber
    A.make_transcriber = maker
    BROADCAST.clear()
    await apply("whisper_model", "medium")
    check("the old model goes on while the new one loads", APP.state.transcriber is old)
    await APP.state.speech_model_task
    check("the choice loads that model", made == ["medium"], made)
    check("...and it takes over, hints and language as the settings say", model_in_use() == "medium" and APP.state.transcriber.given == (CONFIG.whisper_hint, []), APP.state.transcriber.__dict__)
    notes = [m.get("text") for m in BROADCAST if m.get("type") == "notice"]
    check("the panel is told it loads, and when it is ready", len(notes) == 2 and all("medium" in n for n in notes), notes)
    check("the panel hears that speech is there", any(m.get("type") == "status" and m.get("audio") for m in BROADCAST), BROADCAST)

    # one that cannot be had: a download with no network
    def no_model(cfg, model="", *a, **k):
        raise OSError("no connection to the model's site")
    A.make_transcriber = no_model
    now = APP.state.transcriber
    BROADCAST.clear()
    await apply("whisper_model", "small")
    await APP.state.speech_model_task
    check("a model that cannot be had leaves the one in use", APP.state.transcriber is now)
    check("...and the choice back on it, so the next start finds a model", SETTINGS.get("whisper_model") == "medium", SETTINGS.get("whisper_model"))
    warned = [m for m in BROADCAST if m.get("type") == "notice" and m.get("level") == "bad"]
    check("...and says so", len(warned) == 1 and "small" in warned[0]["text"], BROADCAST)
    check("...and the panel's choice shows it", any(m.get("type") == "settings" and m.get("values") == {"whisper_model": "medium"} for m in BROADCAST), BROADCAST)
    A.make_transcriber = lambda cfg, model="", *a, **k: tr.NullTranscriber()   # "auto": no faster-whisper for it, and no exception
    await apply("whisper_model", "small")
    await APP.state.speech_model_task
    check("one that comes back empty-handed counts the same", APP.state.transcriber is now and SETTINGS.get("whisper_model") == "medium")

    # two choices one after the other: the last one stands
    gate = asyncio.Event()

    def slow(cfg, model="", *a, **k):
        return Stand(model)
    A.make_transcriber = slow
    await apply("whisper_model", "small")
    await apply("whisper_model", "medium")
    await asyncio.sleep(0.2)
    check("the last of two quick choices is the one in use", model_in_use() == "medium", model_in_use())
    APP.state.transcribe_worker.cancel()

    # the next start: a saved model that cannot be had gives way to the environment's
    print("[the next start]")
    SETTINGS.values["whisper_model"] = "medium"
    tried = []

    def start_maker(cfg, model="", *a, **k):
        tried.append(model)
        return tr.NullTranscriber() if model == "medium" else Stand(model)
    A.make_transcriber = start_maker
    worker = A.transcription_worker
    A.transcription_worker = lambda app: asyncio.sleep(0)
    was_tr, was_audio = A.CONFIG.transcriber, A.CONFIG.audio_enabled
    A.CONFIG.transcriber, A.CONFIG.audio_enabled = "auto", True
    await A.load_speech(APP)
    envs = A.CONFIG.whisper_model   # the environment's own (large-v3-turbo unless SIDENOTE_WHISPER_MODEL names another)
    check("a saved model that cannot be had gives way to the environment's at the next start", tried == ["medium", envs] and model_in_use() == envs, tried)
    check("...and the choice says which runs", SETTINGS.get("whisper_model") == envs, SETTINGS.get("whisper_model"))
    SETTINGS.values["whisper_model"] = "medium"
    tried.clear()

    def raising(cfg, model="", *a, **k):   # SIDENOTE_TRANSCRIBER=faster-whisper raises when it cannot load
        tried.append(model)
        if model == "medium":
            raise OSError("no connection to the model's site")
        return Stand(model)
    A.make_transcriber = raising
    await A.load_speech(APP)
    check("so does one that raises", tried == ["medium", envs] and model_in_use() == envs and SETTINGS.get("whisper_model") == envs, tried)
    # A choice made while the start's load runs: that choice's own load settles it
    SETTINGS.values["whisper_model"] = "small"
    mine = Stand("medium")
    APP.state.transcriber = mine

    def choose_meanwhile(cfg, model="", *a, **k):
        SETTINGS.values["whisper_model"] = "medium"
        return Stand(model)
    A.make_transcriber = choose_meanwhile
    await A.load_speech(APP)
    check("the start's load does not undo a choice that has taken over while it ran", APP.state.transcriber is mine and SETTINGS.get("whisper_model") == "medium", model_in_use())
    # ...and with that choice still loading, the start's model hears meanwhile, and is what is left when the choice cannot be had
    SETTINGS.values["whisper_model"] = "small"
    APP.state.transcriber = tr.NullTranscriber()
    A.make_transcriber = choose_meanwhile
    await A.load_speech(APP)
    check("a choice still loading: the start's model hears meanwhile", model_in_use() == "small" and SETTINGS.get("whisper_model") == "medium", APP.state.transcriber.__dict__)
    SETTINGS.values["whisper_model"] = "medium"
    A.make_transcriber = lambda cfg, model="", *a, **k: tr.NullTranscriber()
    now = APP.state.transcriber
    await A.change_speech_model(APP, "small", "medium")
    check("...and when it cannot be had, the panel's choice and what runs agree", APP.state.transcriber is now and SETTINGS.get("whisper_model") == "small")
    BROADCAST.clear()
    SETTINGS.values["whisper_model"] = "medium"
    A.make_transcriber = lambda cfg, model="", *a, **k: tr.NullTranscriber() if model == "medium" else Stand(model)
    await A.load_speech(APP)
    check("a panel open at the start hears that the saved model gave way", any(m.get("type") == "settings" and m.get("values") == {"whisper_model": envs} for m in BROADCAST), BROADCAST)
    SETTINGS.values["whisper_model"] = "medium"
    tried.clear()
    A.make_transcriber = lambda cfg, model="", *a, **k: (tried.append(model), Stand(model))[1]
    await A.load_speech(APP)
    check("a saved model that loads is the one that runs", tried == ["medium"] and model_in_use() == "medium", tried)
    # A choice that loaded first has its worker running: the start's load, ending after it, starts no second one
    SETTINGS.values["whisper_model"] = "small"
    started = []
    A.transcription_worker = lambda app: (started.append(app), asyncio.sleep(0))[1]
    A.make_transcriber = lambda cfg, model="", *a, **k: Stand(model)
    running = asyncio.create_task(asyncio.sleep(60))
    APP.state.transcribe_worker = running
    await A.load_speech(APP)
    check("a worker already running is the one that goes on: a second would cut every sentence twice",
          started == [] and APP.state.transcribe_worker is running and model_in_use() == "small", started)
    running.cancel()
    await asyncio.gather(running, return_exceptions=True)
    await A.load_speech(APP)
    check("...and one that has ended is started again", len(started) == 1 and APP.state.transcribe_worker is not running, started)
    await asyncio.gather(APP.state.transcribe_worker, return_exceptions=True)
    # auto with no faster-whisper that loads: the stand-in comes back, which is a model that did not load, not one still
    # loading (the panel's Sound card and Maintenance said "loading" for good)
    APP.state.transcriber, APP.state.speech_failed = tr.NullTranscriber(), False
    SETTINGS.values["whisper_model"] = A.CONFIG.whisper_model
    A.make_transcriber = lambda cfg, model="", *a, **k: tr.NullTranscriber()
    BROADCAST.clear()
    await A.load_speech(APP)
    said = [m["speech"] for m in BROADCAST if m.get("type") == "status" and "speech" in m]
    check("auto with no model that loads: said as failed, not as loading for good",
          APP.state.speech_failed is True and said == [{"state": "failed", "remote": False}], said)
    APP.state.speech_failed = False
    # The start gives way in the speech service to a choice made while it waited (Superseded), and that choice cannot be
    # had: the setting goes back to the saved model, which is then loaded as the start loads it. Nothing loaded it: no
    # speech, the Sound card "loading" for good, until the server started again
    SETTINGS.values["whisper_model"] = "medium"
    APP.state.transcriber, APP.state.transcribe_worker = tr.NullTranscriber(), None
    tried.clear()

    def given_way(cfg, model="", *a, **k):
        tried.append(model)
        if k.get("defer") and len(tried) == 1:
            SETTINGS.values["whisper_model"] = "broken"   # the panel's choice, asked for in the service meanwhile
            raise tr.Superseded("a model chosen meanwhile was asked for there")
        if model == "broken":
            raise RuntimeError("no such model on the model's site")
        return Stand(model)
    A.make_transcriber = given_way
    APP.state.speech_task = asyncio.create_task(A.load_speech(APP))
    await APP.state.speech_task
    await A.change_speech_model(APP, "medium", "broken")
    if APP.state.speech_task is not None and not APP.state.speech_task.done():
        await APP.state.speech_task
    check("a choice the start gave way to that cannot be had: the saved model it goes back to is loaded",
          model_in_use() == "medium" and SETTINGS.get("whisper_model") == "medium" and tried == ["medium", "broken", "medium"],
          (model_in_use(), SETTINGS.get("whisper_model"), tried))
    await asyncio.gather(*(t for t in (APP.state.transcribe_worker,) if t is not None), return_exceptions=True)
    # ...but a client in use whose speech service is down for now has its model, and its own look brings it back: a choice
    # that fails meanwhile starts nothing again. Started, the start failed too, said so a second time and kept asking
    class Unreached(Stand):
        available = False   # the service did not answer the last look (RemoteTranscriber.available follows it)

        def __init__(self, model):
            super().__init__(model)
            self.model_name = model
    gone = Unreached("small")
    APP.state.transcriber, SETTINGS.values["whisper_model"] = gone, "medium"
    finished = asyncio.create_task(asyncio.sleep(0))
    await finished
    APP.state.speech_task = finished
    BROADCAST.clear()

    def down(cfg, model="", *a, **k):
        raise tr.ServiceDown("the speech service does not answer")
    A.make_transcriber = down
    await A.change_speech_model(APP, "small", "medium")
    told = [m for m in BROADCAST if m.get("type") == "notice" and m.get("level") == "bad"]
    check("a choice that fails while the speech service is down starts nothing again: the client in use keeps its model",
          APP.state.speech_task is finished and APP.state.transcriber is gone and len(told) == 1, (APP.state.speech_task, told))
    APP.state.speech_task = None
    A.make_transcriber = real_make
    A.transcription_worker = worker
    A.CONFIG.transcriber, A.CONFIG.audio_enabled = was_tr, was_audio


def sound_rates():
    """The sound's rate as the capture program sends it: a whole number of 8 to 48 kHz. Any other sized the buffer by it: a
    huge one never trimmed it and the server's memory grew with every message, 0 emptied it, and a rate changed mid-stream
    read the old sound at the new one."""
    print("[the sound's rate]")
    A.STATE.__init__()
    pcm = b"\0\0" * 1600
    refused = [A.STATE.push_audio(pcm, sr) for sr in (10 ** 12, 0, True, "16000", 16000.0, 7999, 48001)]
    check("a rate no speech model is given is left out, the buffer untouched",
          not any(refused) and len(A.STATE.audio_buffer) == 0, (refused, len(A.STATE.audio_buffer)))
    kept = A.STATE.push_audio(pcm, 16000) and A.STATE.push_audio(pcm, 16000)
    changed = A.STATE.push_audio(b"\0\0" * 800, 8000)
    check("...16 kHz is kept, and a rate changed mid-stream starts the buffer over at the new one",
          kept is True and changed is True and len(A.STATE.audio_buffer) == 1600 and A.STATE.audio_sr == 8000,
          (kept, changed, len(A.STATE.audio_buffer), A.STATE.audio_sr))
    A.STATE.__init__()


async def worker_follows_the_model():
    """The speech loop reads the transcriber at each pass, so the sentence being cut is not lost at a swap."""
    print("[the loop follows the choice]")

    class Ear(Stand):
        def __init__(self, model):
            super().__init__(model)
            self.asked = 0

        def speech_segments(self, tail, sr):
            return []

        def transcribe(self, pcm, sr):
            self.asked += 1
            return ""
    first, second = Ear("small"), Ear("medium")
    A.STATE.__init__()
    A.STATE.audio_sr = 16000
    app = types.SimpleNamespace(state=types.SimpleNamespace(transcriber=first))
    was = A.CONFIG.transcribe_interval
    A.CONFIG.transcribe_interval = 0.2
    first.speech_segments = second.speech_segments = lambda tail, sr: [(0, 16000)]
    task = asyncio.create_task(A.transcription_worker(app))
    for _ in range(4):
        A.STATE.push_audio(b"\0\0" * 3200, 16000)
        await asyncio.sleep(0.22)
    app.state.transcriber = second
    n = first.asked
    for _ in range(4):
        A.STATE.push_audio(b"\0\0" * 3200, 16000)
        await asyncio.sleep(0.22)
    check("the next pass writes with the new model, and the old one is asked no more", second.asked > 0 and first.asked == n, [first.asked, second.asked])
    check("...without starting over", not task.done())
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    A.CONFIG.transcribe_interval = was


async def worker_lets_go_of_a_replaced_model():
    """A model the panel replaced is not held by the speech loop while no new sound comes (the capture's sound off, a quiet
    room): held until sound came again, it stayed in memory past the moment its memory was given back, 0.8 GB in the
    desktop app."""
    print("[the loop lets go of a replaced model]")
    import gc
    import weakref

    class Ear(Stand):
        def speech_segments(self, tail, sr):
            return [(0, 16000)]   # somebody speaks: the live line is written with this model

        def transcribe(self, pcm, sr):
            return ""
    old = Ear("small")
    A.STATE.__init__()
    A.STATE.audio_sr = 16000
    app = types.SimpleNamespace(state=types.SimpleNamespace(transcriber=old))
    was = A.CONFIG.transcribe_interval
    A.CONFIG.transcribe_interval = 0.2
    task = asyncio.create_task(A.transcription_worker(app))
    for _ in range(3):   # sound arrives: passes that write the live line
        A.STATE.push_audio(b"\0\0" * 3200, 16000)
        await asyncio.sleep(0.22)
    gone = weakref.ref(old)
    app.state.transcriber, old = Ear("medium"), None   # replaced, and no new sound from here on (the buffer stays)
    await asyncio.sleep(0.7)   # passes with nothing new to write
    gc.collect()
    held = [type(r).__name__ for r in gc.get_referrers(gone())] if gone() is not None else []
    check("a replaced model is not held by the loop while no new sound comes", gone() is None, held)
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    A.CONFIG.transcribe_interval = was


async def what_the_engines_are_told():
    print("[what the engines are told about what was heard]")
    import server.pipeline as pl
    from server import analyzer as an
    from server.settings import SETTINGS as S
    words = "So the rebuild took two hours, right?"
    local_text = an.build_user_text(words, 0, True, False)
    check("the first pass is told what is and is not asked of the listener, with the words after it", an.SPEECH_RULE in local_text and local_text.endswith(words), local_text[:80])
    for said in ("듣는 사람에게 묻는", "긴 설명이나 이야기 뒤에 나온 질문도 풉니다", "남이 물었다고 전하는 물음", "스스로 답하는 물음", "right?", "맞죠?", "풀 대상이 없는 경우"):
        check(f"...the rule says: {said}", said in an.SPEECH_RULE, an.SPEECH_RULE)
    check("the words are no longer all declared the problem", "이것을 풀 대상으로 보고" not in local_text, local_text[:120])
    check("the agent is told the same rule", an.SPEECH_RULE in an.speech_request(words) and an.speech_request(words).endswith(words), an.speech_request(words)[:80])
    check("the picking out of the question for the agent knows it too", all(x in an.EXTRACT_SPEECH for x in ("남이 물었다고 전하는 물음", "스스로 답하는 물음", "right?", "`없음`")), an.EXTRACT_SPEECH)
    check("a screen's own request has no such rule", an.SPEECH_RULE not in an.build_user_text("", 0, False, True) and an.SPEECH_RULE not in an.build_user_text("the room's sound", 0, False, True))
    # through the pipeline's own way of making what goes to the agent
    from server.engines import make_engines
    engines = make_engines(A.CONFIG)

    async def nothing(*a, **k):
        return None
    hooks = pl.Hooks(local_ok=lambda: True, agent_ok=lambda: True, notice=nothing, stage=nothing, confirm=nothing, agent_failed=nothing)
    pipe = pl.Pipeline(engines, hooks)

    class Local:
        async def extract(self, images=(), speech=""):
            return "What is a checkpoint?"
    S.values["extract"] = True
    S.values["local_llm"] = True
    S.values["agent_payload"] = "crop"
    images, text, what, heard, _ = await pipe._agent_payload(1, Local(), None, [], 0, words, True, None)
    check("a spoken problem goes to the agent with the rule, and the question written out", images == [] and an.SPEECH_RULE in text and text.endswith("What is a checkpoint?") and heard == "What is a checkpoint?", text[:80])
    S.values["agent_payload"] = "screen"
    frame = types.SimpleNamespace(extra_b64=[], width=100, height=100)
    images, text, what, heard, _ = await pipe._agent_payload(1, Local(), frame, ["image"], 0, words, True, None)
    check("with Whole screen too", images == ["image"] and an.SPEECH_RULE in text, text[:80])
    S.values["agent_payload"] = S.defs["agent_payload"].default

    print("[a spoken problem with no question to pick out]")

    class Reads:
        """The local model: the first pass hands the words on, and the picking out of the question says what `picked` says."""
        region_scale = 1000
        model = "m"

        def __init__(self, picked=an.NO_QUESTION):
            self.picked, self.thought = picked, 0

        def busy_now(self):
            return False

        async def fast(self, images, text, on_delta, **k):
            return an.FastResult(text=None, head="TYPE: work\nROUTE: deep\n", type="work", route="deep", model="m")

        async def extract(self, images=(), speech=""):
            return self.picked

        async def deep(self, *a, **k):
            self.thought += 1
            return an.AnalysisResult(text="TYPE: work\nANSWER: 보고서", model="m (think)")

    class Agent:
        name = "stand-in"
        sent = 0

        def __init__(self):
            self.asked = []

        async def run(self, images, text, on_delta, **k):
            self.asked.append(text)
            self.sent += 1
            await on_delta("TYPE: work\nANSWER: 답")
            return an.AnalysisResult(text="TYPE: work\nANSWER: 답", model="agent")
    warned = []

    async def warn(text):
        warned.append(text)
    for key, value in (("agent_mode", "hard"), ("agent_confirm", False), ("extract", True), ("local_llm", True), ("agent_payload", "crop")):
        S.values[key] = value

    async def solve(picked, by_user=False):
        local, agent = Reads(picked), Agent()
        hooks = pl.Hooks(local_ok=lambda: True, agent_ok=lambda: True, notice=nothing, stage=nothing, confirm=nothing, agent_failed=nothing, warn=warn)
        pipe = pl.Pipeline(types.SimpleNamespace(local=local, agent=agent), hooks)
        out = await pipe.solve(1, None, words, True, nothing, by_user=by_user)
        return out, local, agent
    warned.clear()
    out, local, agent = await solve(an.NO_QUESTION)
    check("nothing to pick out: it ends as nothing to solve", out.text == "TYPE: none" and out.engine == "local", out.text)
    check("...with nothing sent", agent.asked == [] and out.sent == [], agent.asked)
    check("...no report written on somebody's story by the thinking pass", local.thought == 0)
    check("...and no notice", warned == [], warned)
    out, local, agent = await solve("What is a checkpoint?")
    check("a question picked out goes to the agent as before", len(agent.asked) == 1 and agent.asked[0].endswith("What is a checkpoint?") and out.engine == "agent", agent.asked)
    warned.clear()
    out, local, agent = await solve("")
    check("a reading that brought nothing says nothing: the local model answers, and the card says why", local.thought == 1 and agent.asked == [] and len(warned) == 1 and out.text.startswith("TYPE: work"), [local.thought, warned])
    out, local, agent = await solve(an.NO_QUESTION, by_user=True)
    check("asked for by hand, it is solved all the same", local.thought == 1 and out.text.startswith("TYPE: work"), out.text)
    real = an.LocalLlmAnalyzer(A.CONFIG)
    await real._client.aclose()

    async def says(text):
        async def plain(system, images, request, tokens):
            return text
        real._plain = plain
        return await real.extract(speech=words)
    check("the model's own word for none is told apart", await says("없음") == an.NO_QUESTION and await says("`없음`\n") == an.NO_QUESTION, await says("없음"))
    check("from a reading that brought nothing", await says("") == "" and await says("  \n") == "", repr(await says("")))
    check("and from a question", (await says("What is a checkpoint?")) == "What is a checkpoint?")
    S.values["agent_mode"] = S.defs["agent_mode"].default

    print("[one answer language for a spoken problem]")
    rule = "음성으로 들어온 문제는 어느 언어로 들렸든 ANSWER 줄, 답안 문단, 해설을 모두 한국어로 쓴다"
    for name, prompt in (("the agent", an.SYSTEM_PROMPT), ("the local model", an.LOCAL_SYSTEM_PROMPT)):
        check(f"{name} is told one language for a spoken problem", rule in prompt, prompt[:60])
        check(f"{name} is not told to follow the language it was heard in", "음성이 영어로 들어오면" not in prompt)
        check(f"{name} keeps the rule for a problem on the screen in English", "화면의 문제가 영어로 되어 있으면" in prompt)
    check("the local model's answer line says the same", "한국어 문제나 음성으로 들어온 문제면 요지" in an.LOCAL_SYSTEM_PROMPT)
    for text in (an.build_user_text(words, 0, True, False), an.speech_request(words)):
        check("and the request says it where the words are, the same for both engines", "들린 언어와 상관없이 ANSWER 줄과 본문을 모두 한국어로 씁니다" in text, text[:300])
    was = an.i18n.LANG
    an.i18n.LANG = "en"
    for name, prompt in (("the agent", an.in_answer_language(an.SYSTEM_PROMPT)), ("the local model", an.in_answer_language(an.LOCAL_SYSTEM_PROMPT))):
        check(f"with the panel in English, {name} is told English for a spoken problem", "음성으로 들어온 문제는 어느 언어로 들렸든 ANSWER 줄, 답안 문단, 해설을 모두 영어(English)로 쓴다" in prompt and rule not in prompt)
    for text in (an.build_user_text(words, 0, True, False), an.speech_request(words)):
        check("...and the request too", "모두 영어(English)로 씁니다" in text and "모두 한국어로" not in text, text[:300])
    an.i18n.LANG = was

    print("[the route's word where the type goes]")
    check("`TYPE: fast` is no kind of answer", an.without_route("TYPE: fast\nROUTE: fast\nANSWER: 답\n풀이") == "TYPE: other\nANSWER: 답\n풀이", an.without_route("TYPE: fast\nROUTE: fast\nANSWER: 답\n풀이"))
    check("...nor is `TYPE: deep`", an.without_route("TYPE: deep\nANSWER: 답") == "TYPE: other\nANSWER: 답")
    check("a real type stays, and only the head is read", an.without_route("TYPE: essay\nROUTE: fast\nANSWER: 답\nTYPE: fast") == "TYPE: essay\nANSWER: 답\nTYPE: fast", an.without_route("TYPE: essay\nROUTE: fast\nANSWER: 답\nTYPE: fast"))
    told = []

    async def wrote(text):
        told.append(text)
    gate = an._RouteGate(wrote)
    await gate.feed("TYPE: fast\nROUTE: fast\nANSWER: 답\n")
    check("through the first pass's gate, the panel gets a type it knows", "".join(told).startswith("TYPE: other\n") and gate.type == "other", ["".join(told), gate.type])

    print("[no emoji in the local model's headings]")
    feed = lambda text, step=3: "".join(f.feed(text[i:i + step]) for i in range(0, len(text), step))   # noqa: E731
    f = an._HeadingMarks()
    check("a mark before a heading's title goes, with its space", feed("### 💡 핵심 아이디어\n풀이") == "### 핵심 아이디어\n풀이", feed)
    f = an._HeadingMarks()
    check("whatever pieces the stream cuts it in", feed("#### ⚙️ 복잡도 분석\n", 1) == "#### 복잡도 분석\n")
    f = an._HeadingMarks()
    check("a bold line that stands as a heading too", feed("**✅ 1단계: 원인**\n") == "**1단계: 원인**\n")
    f = an._HeadingMarks()
    check("a mark in a table's cell stays: it can be all the cell says", feed("| GET | ✅ |\n") == "| GET | ✅ |\n")
    f = an._HeadingMarks()
    check("so does one in the body", feed("본문 💡 그대로\n") == "본문 💡 그대로\n")
    for line in ("* A ✅\n", "*   **A**: ✅\n", "**정답: ❌**\n", "### 1️⃣ 첫째\n", "### 정답 ✅\n", "- ✅ 항목\n"):
        f = an._HeadingMarks()
        check(f"and one that says something: {line.strip()}", feed(line) == line, feed)
    f = an._HeadingMarks()
    code = "```python\n# 💡 a comment\n** ✅\n```\n### 🔍 뒤\n"
    check("and one in code; the heading after the code is read again", feed(code) == "```python\n# 💡 a comment\n** ✅\n```\n### 뒤\n", feed)
    f = an._HeadingMarks()
    plain = "TYPE: essay\nANSWER: 답 → 값 ①\n\n### 제목 (C++ → Rust)\n- 항목\n"
    check("what is no emoji is not touched", feed(plain) == plain)

    # through the local model's own stream: what the panel is sent and what is kept
    import json as _json

    class Sse:
        def __init__(self, lines):
            self.lines = lines

        def stream(self, method, url, json=None):
            outer = self

            class Resp:
                status_code = 200

                async def aiter_lines(self):
                    for line in outer.lines:
                        yield line

                async def aread(self):
                    return b""

            class Ctx:
                async def __aenter__(self):
                    return Resp()

                async def __aexit__(self, *a):
                    return False
            return Ctx()

        async def aclose(self):
            pass
    local = an.LocalLlmAnalyzer(A.CONFIG)
    await local._client.aclose()

    async def ready(*a):
        return None
    local._ready = ready
    answer = "TYPE: essay\nANSWER: 답\n\n### 💡 핵심\n풀이 💡\n"
    chunk = lambda d: "data: " + _json.dumps({"choices": [{"delta": {"content": d}}]})   # noqa: E731
    local._client = Sse([chunk(answer[i:i + 4]) for i in range(0, len(answer), 4)] + ["data: [DONE]"])
    sent = []

    async def on_delta(text):
        sent.append(text)
    out, *_ = await local._stream({"model": "m", "messages": []}, on_delta)
    check("through the stream, the panel gets it without the mark", "".join(sent) == "TYPE: essay\nANSWER: 답\n\n### 핵심\n풀이 💡\n", "".join(sent))
    check("...and the answer kept is the same", out == "".join(sent), out)


async def the_loop_does_not_wait_on_the_speech_service():
    """The speech service takes the language and the terms over HTTP once the sentence it is writing down is done (seconds
    with the larger model): set on the server's loop, every panel and the capture waited that long."""
    print("[the server's loop while the speech service is busy]")

    class Slow:
        """A model in the speech service, mid-sentence: each setting waits for the decode."""
        available = True

        def __init__(self):
            self._language = "auto"
            self.hints = None

        @property
        def language(self):
            return self._language

        @language.setter
        def language(self, value):
            time.sleep(0.6)
            self._language = value

        def set_hints(self, hint, extra=()):
            time.sleep(0.6)
            self.hints = (hint, list(extra))
    was = APP.state.transcriber
    APP.state.transcriber = slow = Slow()
    gaps, stop = [], asyncio.Event()

    async def tick():   # what the loop does meanwhile: a panel's message, a frame
        last = time.monotonic()
        while not stop.is_set():
            await asyncio.sleep(0.02)
            now = time.monotonic()
            gaps.append(now - last)
            last = now
    ticker = asyncio.create_task(tick())
    try:
        await apply("speech_lang", "en")
        await apply("speech_terms", ["Kafka"])
    finally:
        stop.set()
        await ticker
        APP.state.transcriber = was
        SETTINGS.values["speech_lang"] = "auto"
        SETTINGS.values["speech_terms"] = []
    check("the language and the terms reach the model, and the loop goes on while the service takes them",
          slow.language == "en" and slow.hints is not None and max(gaps) < 0.3, (slow.language, slow.hints, round(max(gaps), 2)))


async def the_speech_service_down_is_said():
    """A speech service that does not answer is down on the panel, Maintenance and status, where they said "on" beside a
    container that was gone; the watch looks while no one speaks and tells the panels when it changes."""
    print("[the speech service down]")

    class Remote:
        available = True

        def __init__(self):
            self.reachable = True
            self.looks = 0

        def probe(self):
            self.looks += 1
            self.reachable = self.looks < 2   # answers the first look, not the second
    was, url, how, on = APP.state.transcriber, A.CONFIG.speech_url, A.CONFIG.transcriber, A.CONFIG.audio_enabled
    APP.state.transcriber, A.CONFIG.speech_url = Remote(), "http://speech:8779"
    A.CONFIG.transcriber, A.CONFIG.audio_enabled = "auto", True   # speech on, in the service
    BROADCAST.clear()
    look = A.SPEECH_LOOK_SEC
    A.SPEECH_LOOK_SEC = 0.05
    try:
        up = A.speech_state(APP)
        watch = asyncio.create_task(A.speech_watch(APP))
        await asyncio.sleep(0.4)
        watch.cancel()
        await asyncio.gather(watch, return_exceptions=True)
        down = A.speech_state(APP)
        told = [m["speech"] for m in BROADCAST if m.get("type") == "status" and "speech" in m]
    finally:
        A.SPEECH_LOOK_SEC = look
        APP.state.transcriber, A.CONFIG.speech_url = was, url
        A.CONFIG.transcriber, A.CONFIG.audio_enabled = how, on
    check("a speech service that answers is on, said as the service's", up == {"state": "on", "remote": True}, up)
    check("...one that stops answering is down, and the panels are told once", down == {"state": "down", "remote": True}
          and told == [{"state": "down", "remote": True}], (down, told))
    # gone already at the first look: told too (the first look only set what it compared with, and the panels kept "on")
    gone = Remote()
    gone.looks = 1
    APP.state.transcriber, A.CONFIG.speech_url = gone, "http://speech:8779"
    A.CONFIG.transcriber, A.CONFIG.audio_enabled = "auto", True
    A.SPEECH_LOOK_SEC = 0.05
    BROADCAST.clear()
    try:
        watch = asyncio.create_task(A.speech_watch(APP))
        await asyncio.sleep(0.2)
        watch.cancel()
        await asyncio.gather(watch, return_exceptions=True)
        first = [m["speech"] for m in BROADCAST if m.get("type") == "status" and "speech" in m]
    finally:
        A.SPEECH_LOOK_SEC = look
        APP.state.transcriber, A.CONFIG.speech_url = was, url
        A.CONFIG.transcriber, A.CONFIG.audio_enabled = how, on
    check("...gone at the watch's first look: the panels are told", first[:1] == [{"state": "down", "remote": True}], first)


async def the_speech_service_late():
    """The speech service up after the server's first load gave up (an image still pulled, a download that failed once): asked
    again until it loads, with the panel's choice kept and the panel told when speech is back. It said failed until the
    server started again. And a choice loading beside the service's client in use: that client loads nothing again while it
    does, and is back as it was when the choice cannot be had."""
    print("[the speech service late, and a choice loading beside its client]")
    tries = []

    class Remote(Stand):
        retired = False

    def late(cfg, model="", *a, **k):   # two tries find no service, the third loads
        tries.append(model)
        if len(tries) < 3:
            raise tr.ServiceDown("the speech service at http://speech:8779 does not answer (ConnectError)")
        return Remote(model)
    was = (A.make_transcriber, A.transcription_worker, A.CONFIG.speech_url, A.CONFIG.transcriber, A.CONFIG.audio_enabled,
           A.SPEECH_RETRY_SEC, SETTINGS.values.get("whisper_model"))
    A.make_transcriber, A.transcription_worker = late, (lambda app: asyncio.sleep(0))
    A.CONFIG.speech_url, A.CONFIG.transcriber, A.CONFIG.audio_enabled = "http://speech:8779", "auto", True
    A.SPEECH_RETRY_SEC = (0.05, 0.1)
    SETTINGS.values["whisper_model"] = "medium"              # the panel's choice, not the environment's
    APP.state.transcriber, APP.state.speech_failed = tr.NullTranscriber(), False
    BROADCAST.clear()
    try:
        await asyncio.wait_for(A.load_speech(APP), 10)
        notes = [(m.get("level"), m.get("text")) for m in BROADCAST if m.get("type") == "notice"]
        check("a service not up yet is asked again until it loads, the panel's choice kept",
              tries == ["medium"] * 3 and model_in_use() == "medium" and SETTINGS.get("whisper_model") == "medium"
              and APP.state.speech_failed is False, (tries, model_in_use(), SETTINGS.get("whisper_model")))
        check("...said once as not loaded, and once as ready", [lvl for lvl, _ in notes] == ["bad", "done"], notes)
        # a choice beside the client in use: retired while it loads, and back when it cannot be had
        inuse = APP.state.transcriber
        seen = {}

        def broken(cfg, model="", *a, **k):
            seen["retired while loading"] = inuse.retired
            raise OSError("no such model")
        A.make_transcriber = broken
        SETTINGS.values["whisper_model"] = "small"            # as the panel's choice sets it before its load
        await A.change_speech_model(APP, "medium", "small")
        check("the client in use loads nothing again while a choice loads, and is back when it cannot be had",
              seen.get("retired while loading") is True and inuse.retired is False and APP.state.transcriber is inuse
              and SETTINGS.get("whisper_model") == "medium", (seen, inuse.retired, SETTINGS.get("whisper_model")))
        A.make_transcriber = lambda cfg, model="", *a, **k: Remote(model)
        SETTINGS.values["whisper_model"] = "small"
        await A.change_speech_model(APP, "medium", "small")
        check("...and stays retired when it has been replaced", inuse.retired is True and model_in_use() == "small")
        # a second choice made while the first was being set up (its language and terms): the first is not put in use
        in_use, ready = APP.state.transcriber, A.ready_speech

        def chosen_again(tr_):
            SETTINGS.values["whisper_model"] = "large-v3-turbo"
        A.ready_speech = chosen_again
        SETTINGS.values["whisper_model"] = "medium"
        BROADCAST.clear()
        await A.change_speech_model(APP, "small", "medium")
        A.ready_speech = ready
        told = [m.get("text") for m in BROADCAST if m.get("type") == "notice" and m.get("level") == "done"]
        check("a choice made while the one before it was set up: that one is not put in use, nor said ready",
              APP.state.transcriber is in_use and not told, (model_in_use(), told))
        # the start, asked to give way in the speech service to a choice made meanwhile, leaves it all to that choice
        def gave_way(cfg, model="", *a, **k):
            raise tr.Superseded("a model chosen meanwhile was asked for there")
        A.make_transcriber = gave_way
        SETTINGS.values["whisper_model"] = "medium"
        now_in_use = APP.state.transcriber
        BROADCAST.clear()
        done = await A.load_speech_once(APP)
        check("...and the start that gave way to a choice changes nothing: no fall back, no failure said",
              done is True and APP.state.transcriber is now_in_use and SETTINGS.get("whisper_model") == "medium"
              and not [m for m in BROADCAST if m.get("type") in ("notice", "settings")], BROADCAST)
    finally:
        (A.make_transcriber, A.transcription_worker, A.CONFIG.speech_url, A.CONFIG.transcriber, A.CONFIG.audio_enabled,
         A.SPEECH_RETRY_SEC, SETTINGS.values["whisper_model"]) = was
        APP.state.speech_failed = False


async def main():
    await the_loop_does_not_wait_on_the_speech_service()
    await the_speech_service_down_is_said()
    await the_speech_service_late()
    await settings_act_at_once()
    await model_choice()
    sound_rates()
    await worker_follows_the_model()
    await worker_lets_go_of_a_replaced_model()
    await what_the_engines_are_told()


asyncio.run(main())
print(f"==== {len(PASS)} passed, {len(FAIL)} failed ====")
sys.exit(1 if FAIL else 0)
