"""Audio transcription backends.

The core pipeline runs without any speech dependency (NullTranscriber). Install
server/requirements-audio.txt to enable faster-whisper; "auto" picks it up.
Transcription is CPU-bound, so callers run .transcribe() in a thread executor.
With SIDENOTE_SPEECH_URL the model runs in a service of its own (server/speech_service.py,
compose's speech, the chart's speech Deployment) and RemoteTranscriber asks it over HTTP.
"""
from __future__ import annotations

import logging
import os
import re
import threading
import time

from . import forksafe

log = logging.getLogger("sidenote.transcriber")


class NullTranscriber:
    """No-op backend: audio is buffered but never transcribed."""

    available = False

    def transcribe(self, pcm_bytes: bytes, sample_rate: int) -> str:
        return ""


LANGS = ("ko", "en")  # speech languages the tool supports

# Whisper decides the language from the utterance in front of it, and a short one does not hold
# enough of it. Measured on 126 spans cut out of real recordings: 32 of the 108 Korean
# ones were read as English, while not one of the 18 English ones was read as Korean. English is
# where it lands when a clip is too short to tell. The confidence it hands back does not mark the
# wrong ones (median p(en) 0.96 on them); length does (15 of 42 spans of 0.8 s wrong against 6 of 42
# of 2 s); and deciding by which language the decoder scores the sound higher is worse still (38 of
# 126 wrong, because an English reading of Korean speech comes back as a confident stock phrase).
#
# So the session votes: each utterance adds its length times the odds Whisper gave each language to
# a decayed vote, and an utterance read as English while the session has been speaking Korean is
# decoded again as Korean. Only that direction. Letting the vote push Korean into English as well
# was measured and is worse than doing nothing: over one sitting it turned 12 utterances back to
# Korean but pushed 8 Korean ones into English, where Whisper writes down things nobody said
# ("Thank you for watching. Have a nice weekend." for small talk about the weather).
#
# Measured over one sitting that goes Korean, then English, then Korean again, which is the hardest
# case for this because the English part is spoken into a Korean vote: 32 of 126 read as the wrong
# language without it, 16 with. Korean read as English 32 -> 14, English read as Korean 0 -> 2 (one
# of those two came back in English anyway, the other came back empty). The wrong ones long enough
# to be sent on as a question, which is what costs an answer nobody asked for: 19 -> 12. The second
# decode it sometimes needs costs 4 ms on a median utterance of 1270.
#
# Those spans were all 2 s or shorter. A whole sentence is another matter, and Whisper can tell it: of 73 English sentences read by
# people, held to Korean 30 came back in Korean with what was said lost, 12 of them as one phrase over and over, while each had
# p(en) of 0.97 or more (0.94 or more over its first 3 s). Of 457 Korean ones, clean and with noise over a phone's band, cut from
# 3 s up to the whole, 13 of 1830 were read as English and none of those reached 0.6, where at 2 s one reached 0.9. So what is at
# least HOLD_SEC long and that sure stays as it sounds.
#
# Pinning the language in the panel remains the whole fix; this is for `auto`.
VOTE_MIN = 1.0      # seconds of evidence (length x odds) before the vote decides anything
VOTE_SHARE = 0.6    # how much of the vote the leading language needs
VOTE_DECAY = 0.7    # per utterance: the vote remembers about the last three, so somebody who
                    # switches language is followed instead of overruled for the next ten
VOTE_TOWARDS = "ko"  # the one language the vote may move an utterance to
HOLD_SEC = 3.0       # an utterance this long is held to the vote only when Whisper is not sure of it: shorter ones it can be wrong about
HOLD_SURE = 0.8      # the odds that count as sure, between the Korean misread at 0.6 at most and the English at 0.94 at least
HELD_SENTENCE_SEC = 12.0   # as long as a sentence is: decoded once when the vote holds it to Korean

# The live line is read from whatever the last seconds hold, a sentence cut off in mid-word among it. A few cuts send Whisper
# round on one sound ("the database kept ffffffff") to the limit of its tokens, and with its retries at each higher
# temperature one pass took 26 s of a quiet CPU and 67 s of a busy one. The utterances wait behind it in the same loop, and
# what was said meanwhile fell out of the tail, a question among it. So this reading gets no retries, and no more tokens
# than speech makes, which ends the same pass in 5 s. Fast Korean is about 14 tokens a second.
LIVE_TOKENS_PER_SEC = 15
LIVE_TOKENS_MAX = 200    # with the longest prompt (PROMPT_TOKENS) Whisper's 448 leaves about this; asked for more it raises an error
LOOP_RATIO = 2.4         # the compression ratio over which Whisper itself calls a text a loop, and would try again
LOOP_RE = re.compile(r"(\S.{0,11}?)\1{4,}", re.S)   # a piece of up to 12 characters, five times running or more

# What Whisper writes when it is given near silence. Heard here every few seconds with nothing but
# room noise ("Thank you." over and over), which filled the live transcript and the
# log with words nobody said. Only a whole transcription that is one of these is dropped; the same
# words inside a real sentence are left alone.
FILLER = {
    "thank you", "thank you.", "thanks for watching", "thanks for watching!", "thank you for watching",
    "you", "bye", "bye.", "please subscribe", "subscribe to my channel", "작은 소리", "음악",
    "감사합니다", "감사합니다.", "시청해주셔서 감사합니다", "구독과 좋아요 부탁드립니다", "다음 영상에서 만나요",
    "자막 제공 배달의민족", "mbc 뉴스", "시청해 주셔서 감사합니다",
}


def filler(text: str) -> bool:
    """The whole of what was heard is one of Whisper's stock phrases for silence."""
    t = " ".join(text.lower().split()).strip(" .!?~…\"'")
    return bool(t) and (t in FILLER or t.rstrip(".") in FILLER)


# Whisper keeps the last 223 tokens of the text it is given before the audio: half its 448-token context, less one
# (faster_whisper's WhisperModel.get_prompt). A longer prompt loses its beginning, which is where a person's own words
# go, so the prompt is cut to this before it is handed over, from its end.
PROMPT_TOKENS = 223


def unlooped(segment) -> str:
    """A segment's words without the sound Whisper went round on, for a reading that does not try again."""
    text = segment.text.strip()
    if getattr(segment, "compression_ratio", 0.0) <= LOOP_RATIO:
        return text
    loop = LOOP_RE.search(text)
    return text[:loop.start()].strip() if loop else text


def hint_words(hint) -> dict:
    """The hint as {language: text}: one text serves both languages, a dict is taken as it is, nothing is no hint."""
    if isinstance(hint, dict):
        return {lang: str(text) for lang, text in hint.items() if text}
    return {lang: str(hint) for lang in LANGS} if hint else {}


class FasterWhisperTranscriber:
    """faster-whisper backend. Expects 16-bit mono PCM.

    language: "ko" | "en" pins the speech language; "auto" detects it but only between
    Korean and English: plain auto-detect can call a short clip Japanese or Chinese,
    so a detection outside those two is redone with the likelier of ko/en, and a session
    that has been speaking Korean has an utterance read as English decoded as Korean
    (VOTE_TOWARDS above). It is settable at runtime so the panel can switch it, and
    switching clears the vote.
    """

    available = True

    def __init__(self, model_size: str = "base", compute_type: str = "int8", language: str = "auto",
                 hint: str | dict = "", cpu_threads: int = 4, live_model: str = "", reuse=None):
        # Lazy, heavy imports kept inside so the module import stays cheap.
        import numpy  # noqa: F401  (validated here, used in transcribe)
        from faster_whisper import WhisperModel, download_model

        self._np = numpy
        self._language = language if language in LANGS else "auto"
        self._vote = {l: 0.0 for l in LANGS}   # the session's evidence for each language
        self.voted = ""              # the language the vote settled on, "" while it is undecided
        self.last_language = ""      # what the last transcription was decoded as
        # Technical words Whisper otherwise mishears, given as the previous text: a list for each language, so
        # English speech is primed with English spellings and Korean speech with the way Korean writes them
        self.hints = hint_words(hint)
        self.extra: list[str] = []   # the person's own words (Extra terms), ahead of the built-in ones
        self._prompts: dict = {}     # the prompt for each language, built once per change (prompt())
        # The live line is read again from the last seconds of sound every two seconds while somebody speaks, and a
        # sentence once, when it is over. A larger model for the sentences alone costs that once (DECISIONS note 129):
        # `live_model` reads the live line, `model_size` every sentence. The same name, or none, is one model for both
        self.model_name = model_size
        self.live_name = live_model if live_model and live_model != model_size else model_size
        self.compute_type, self.cpu_threads = compute_type, max(1, int(cpu_threads))
        # `reuse`: the model this one replaces (the panel's Speech model changed). One it already holds under the same name,
        # built the same way, is taken from it: each new model loaded its own copy of the live line's small beside the old
        # one's, four models in memory where three were counted for (compose.yaml, SIDENOTE_SPEECH_MEMORY)
        main_had, live_had = _held(reuse, model_size, compute_type, cpu_threads), None
        if self.live_name != model_size:
            live_had = _held(reuse, self.live_name, compute_type, cpu_threads)
        log.info("loading faster-whisper model=%s%s compute=%s lang=%s threads=%s", model_size,
                 f" (live line: {self.live_name})" if self.live_name != model_size else "", compute_type, self.language, cpu_threads)
        # cpu_threads: without it CTranslate2 decodes on every core the container has, which is
        # the lag the tool is supposed to save the user. num_workers 1: one utterance at a time.
        # Fetched first, outside the spawn lock: a first download takes minutes, and the model in use and every agent's
        # process would wait on that lock for as long.
        where = None if main_had is not None else model_size if os.path.isdir(model_size) else download_model(model_size)
        live_where = None
        if self.live_name != model_size and live_had is None:
            live_where = self.live_name if os.path.isdir(self.live_name) else download_model(self.live_name)
        # Built under the spawn lock: it loads in the background now, beside the CLI checks and the analyses, and its
        # int8 conversion can run in a native parallel region, which a fork must not meet (forksafe.py)
        with forksafe.native_work():
            self._model = main_had if main_had is not None else WhisperModel(
                where, device="cpu", compute_type=compute_type, cpu_threads=max(1, int(cpu_threads)), num_workers=1)
            # the two read in turn, in the one speech loop (app.py, transcription_worker), so they share the threads
            self._live_model = live_had if live_had is not None else None if live_where is None else WhisperModel(
                live_where, device="cpu", compute_type=compute_type, cpu_threads=max(1, int(cpu_threads)), num_workers=1)

    def _told(self, audio):
        """The language of a sentence as the live line's model tells it, (language, {language: odds}), where there are two
        models; None where there is one, or where it cannot tell. Asked to tell it, the sentence model reads the sound
        twice, its encoder once to tell and once to write, and that encoder is what costs: the sentence of 7 s that took
        it 5.5 s with the language pinned took twice that on auto (DECISIONS.md, note 129). The live line's model told
        the language of every utterance before there were two, and the vote's figures are its odds (note 12)."""
        teller = getattr(self, "_live_model", None)
        if teller is None:
            return None
        try:
            language, _, odds = teller.detect_language(audio=audio, vad_filter=True)
        except Exception as exc:   # nothing it can hear: the sentence model tells it as before
            log.debug("the live line's model could not tell the language (%s)", exc)
            return None
        return language, dict(odds or [])

    def _reader(self, live: bool):
        """The model a decode is read with: the live line's own where there is one (live_model), else the sentence model."""
        return (getattr(self, "_live_model", None) or self._model) if live else self._model

    @property
    def language(self) -> str:
        return self._language

    @language.setter
    def language(self, value: str) -> None:
        """Set by the panel while the tool runs. A new choice starts the vote over: what was heard
        under the old one says nothing about the new, and leaving it would carry a Korean session's
        vote into a decode the user has just pinned to English and back."""
        self._language = value if value in LANGS else "auto"
        self._vote = {l: 0.0 for l in LANGS}
        self.voted = ""

    def set_hints(self, hint, extra=()) -> None:
        """The built-in hint ({language: text}, a text for both, or nothing to switch it off) and the person's own
        words, from the panel's settings. The prompts are built again at the next decode."""
        self.hints = hint_words(hint)
        self.extra = [w.strip() for w in extra if isinstance(w, str) and w.strip()]
        self._prompts = {}

    def _tokens(self, text: str) -> int:
        """How many tokens Whisper counts for `text`, as it encodes a prompt (a space before it)."""
        tok = getattr(getattr(self, "_model", None), "hf_tokenizer", None)
        if tok is None:
            return len(text)   # one a character: never fewer than Whisper's own count for these words
        return len(tok.encode(" " + text, add_special_tokens=False).ids)

    def prompt(self, lang: str) -> str | None:
        """What Whisper is given before the audio for a decode in `lang`: the person's own words, then the built-in
        ones for that language, cut from the end to the tokens Whisper keeps. None when there is nothing to give."""
        if lang in self._prompts:
            return self._prompts[lang]
        # each word on its own, so a cut never splits one, and the person's first: those are the last to go here. In an
        # utterance over 30 s Whisper's later windows also take its own text before these, which goes before all of them.
        # A word of the person's that the list has too is said once, as theirs
        mine = {w.lower() for w in self.extra}
        listed = [w.strip() for w in self.hints.get(lang, "").rstrip(".").split(",") if w.strip() and w.strip().lower() not in mine]
        words = self.extra + listed
        text = ", ".join(words)
        while words and self._tokens(text + ".") > PROMPT_TOKENS:
            # the list's first words go first: it ends on the words Whisper most often gets wrong (config.py, WHISPER_HINTS),
            # and its first are those a model mostly writes right unaided. Then the person's own, from their last
            if len(words) > len(self.extra):
                words.pop(len(self.extra))
            else:
                words.pop()
            text = ", ".join(words)
        if len(words) < len(self.extra):   # the person's words alone did not fit: said once per change
            log.warning("speech hint: %d of the %d extra terms fit in what Whisper keeps", len(words), len(self.extra))
        self._prompts[lang] = (text + ".") if text else None   # ended as a sentence, as the hint was measured
        return self._prompts[lang]

    def _decide(self) -> str:
        """The language the session has voted for, or "" while too little has been heard."""
        total = sum(self._vote.values())
        if total < VOTE_MIN:
            return ""
        lead = max(LANGS, key=self._vote.get)
        return lead if self._vote[lead] / total >= VOTE_SHARE else ""

    def _count(self, probs: dict, seconds: float) -> None:
        """Add one utterance to the vote: its length times the odds Whisper gave each language, so a
        half-second guess weighs a fraction of what a long sentence does."""
        for lang in LANGS:
            self._vote[lang] = self._vote[lang] * VOTE_DECAY + seconds * float(probs.get(lang, 0.0))
        settled = self._decide()
        if settled and settled != self.voted:
            log.info("speech language settled on %s (vote ko %.1f / en %.1f)", settled,
                     self._vote["ko"], self._vote["en"])
        self.voted = settled

    def _audio(self, pcm_bytes: bytes, sample_rate: int):
        """16-bit mono PCM -> float32 at 16 kHz (what faster-whisper and its VAD want)."""
        if not pcm_bytes:
            return None
        audio = self._np.frombuffer(pcm_bytes, dtype=self._np.int16).astype(self._np.float32) / 32768.0
        if sample_rate != 16000:
            # cheap linear resample is fine here
            ratio = 16000 / float(sample_rate)
            n_out = int(len(audio) * ratio)
            if n_out <= 0:
                return None
            audio = audio[(self._np.arange(n_out) / ratio).astype(self._np.int64)]
        return audio

    def speech_segments(self, pcm_bytes: bytes, sample_rate: int) -> list[tuple[int, int]]:
        """Silero VAD over 16-bit mono PCM -> [(start, end)] speech spans, in samples of
        the input rate. Fine-grained (short silence/pad) so utterance ends are accurate."""
        from faster_whisper.vad import VadOptions, get_speech_timestamps

        audio = self._audio(pcm_bytes, sample_rate)
        if audio is None:
            return []
        k = sample_rate / 16000.0
        opts = VadOptions(min_silence_duration_ms=300, speech_pad_ms=100)
        with forksafe.native_work():
            spans = get_speech_timestamps(audio, opts)
        return [(int(s["start"] * k), int(s["end"] * k)) for s in spans]

    def transcribe_live(self, pcm_bytes: bytes, sample_rate: int) -> str:
        """The words on the panel's live line, read quickly from the last seconds of sound: no retries and no more tokens
        than speech makes (LIVE_TOKENS_PER_SEC). In whatever language they sound like, where an utterance is held to the
        vote: a window of steady English held to Korean took 14 s for words no use to anyone, and a window is long enough
        for its language to be told."""
        return self.transcribe(pcm_bytes, sample_rate, live=True)

    def transcribe(self, pcm_bytes: bytes, sample_rate: int, live: bool = False) -> str:
        audio = self._audio(pcm_bytes, sample_rate)
        if audio is None:
            return ""
        lang = self._language if self._language in LANGS else None
        seconds = len(audio) / 16000.0
        quick = {}
        held = False
        if live:
            quick = {"temperature": 0.0, "max_new_tokens": min(LIVE_TOKENS_MAX, int(LIVE_TOKENS_PER_SEC * seconds) + 16)}
        # The hint is chosen by the language the decode runs in, and on auto that is known only once the language
        # is detected: the first call is given the hint of the language this session most likely speaks, and is
        # asked again with the right one when the utterance turns out to be in the other
        first = lang or self.voted or self.last_language or LANGS[0]
        model = self._reader(live)
        # The lock keeps a fork() out of the decode (server/forksafe.py). It covers the reading of
        # the segments too: transcribe() settles the language up front and decodes lazily while
        # they are read, so a rejected auto pick costs a detection pass, not a decode.
        with forksafe.native_work():
            told = self._told(audio) if lang is None and not live else None
            if told is None:
                segments, info = model.transcribe(audio, language=lang, vad_filter=True,
                                                  initial_prompt=self.prompt(first), **quick)
            if lang is None:
                detected, probs = told or (info.language, dict(info.all_language_probs or []))
                # Whichever of the two this utterance looks like on its own, then what the session has
                # voted for. The vote is counted from the odds, not from the decision, so an utterance
                # decoded against it still says what it sounded like.
                pick = detected if detected in LANGS else max(LANGS, key=lambda l: probs.get(l, 0.0))
                if not live and self.voted == VOTE_TOWARDS and pick != VOTE_TOWARDS \
                        and (seconds < HOLD_SEC or probs.get(pick, 0.0) < HOLD_SURE):
                    pick = self.voted
                # Counted after, so it never votes on itself; an utterance only (DECISIONS note 12). The live line reads the same
                # 15 s window every 2 s, so it counted that sound about seven times, and one short remark misread as English
                # turned a Korean vote
                if not live:
                    self._count(probs, seconds)
                # Asked again in the language picked, or with that language's hint: nothing has been decoded yet, and
                # a call with the language given detects nothing, so the second call adds no decode and no detection.
                # Told by the live line's model, this is the one call the sentence model gets
                if told or pick != detected or self.prompt(pick) != self.prompt(first):
                    # Held to Korean against what it sounds like, a sentence reads as poor text and Whisper tries it again
                    # at each higher temperature: English of 5 s took 5 to 8 s to come to the words the first try wrote in
                    # 1 s. Longer speech goes round on one phrase at that first try, so the retries stay for it.
                    held = pick != detected and seconds <= HELD_SENTENCE_SEC
                    segments, info = model.transcribe(audio, language=pick, vad_filter=True, initial_prompt=self.prompt(pick),
                                                      **(quick or ({"temperature": 0.0} if held else {})))
            # With no retries a reading may go round on one sound or phrase, which is nothing anyone said
            text = " ".join((unlooped(seg) if live or held else seg.text.strip()) for seg in segments).strip()
        self.last_language = info.language
        if filler(text):
            log.debug("dropped a stock phrase from silence: %r", text)
            return ""
        return text


class UtteranceTracker:
    """Cut a live audio stream into utterances, from VAD spans over its recent tail.

    Positions are absolute sample counts since the stream began, so spans found in
    successive passes over a sliding tail line up. An utterance opens at the first
    speech after the previous one closed and closes at a pause of `end_silence` s --
    found between spans inside the tail, so a pass that runs late (a busy CPU) still
    sees the pause instead of fusing two utterances, or when it reaches `max_len` s
    (continuing speech then carries on in the next one).
    """

    def __init__(self, sample_rate: int, end_silence: float, max_len: float):
        self.end_gap = int(sample_rate * end_silence)
        self.max_len = int(sample_rate * max_len)
        self.jitter = int(sample_rate * 0.3)   # VAD edges wobble between passes over a moving tail
        self.start: int | None = None   # open utterance's first speech sample
        self.last: int | None = None    # latest speech sample heard in it
        self.closed_at = 0              # end of the last closed utterance
        self.split = False              # last close was a max_len cut in mid-speech

    def update(self, spans: list[tuple[int, int]], now: int) -> list[tuple[int, int]]:
        """spans: absolute (start, end) speech spans in the recent tail, in order; now:
        samples received so far. Returns the (start, end) of utterances that closed."""
        done = []
        for s, e in spans:
            if e <= self.closed_at + self.jitter:
                continue                 # speech of a closed utterance (edges wobble)
            if s < self.closed_at:
                if not self.split:
                    continue             # straddles a pause we already closed on: old speech
                s = self.closed_at       # a max_len cut: carry on from the cut
            if self.start is not None and s - self.last >= self.end_gap:
                done.append(self._close(split=False))   # a full pause inside the tail
            if self.start is None:
                self.start, self.split = s, False
            self.last = max(self.last or 0, e)
        if self.start is not None:
            if now - self.last >= self.end_gap:
                done.append(self._close(split=False))
            elif self.last - self.start >= self.max_len:
                done.append(self._close(split=True))
        return done

    def _close(self, split: bool) -> tuple[int, int]:
        done = (self.start, self.last)
        self.closed_at, self.start, self.last, self.split = self.last, None, None, split
        return done

    def flush(self) -> tuple[int, int] | None:
        """Close the open utterance now (e.g. the audio stopped arriving)."""
        return self._close(split=False) if self.start is not None else None


# Whisper's sizes from the lightest: a live line read by a heavier model than the sentences gains nothing
SIZES = ("tiny", "base", "small", "medium", "large-v3-turbo", "large-v3")


REACH_WAIT = 120.0   # seconds a first load waits for a speech service that is still starting
LOAD_POLL = 0.5      # how often a load is followed in the speech service's /health (RemoteTranscriber._follow)
ASK_WAIT = 10.0      # seconds the speech service has to answer a load's ask (it answers at once; 0.14.1's once loaded)


class ServiceDown(RuntimeError):
    """The speech service did not answer: the model asked for is not at fault (app.py keeps the panel's choice)."""


class _Busy(RuntimeError):
    """The speech service loads another model, or has one: a client's model back is not loaded (speech_service.py)."""


class Superseded(RuntimeError):
    """A later model was asked for in the speech service while this one waited or loaded: that one settles which runs, and
    this one is no fault of its own (app.py keeps the later choice, where it took this for a model that cannot be had)."""


def _held(tr, name: str, compute_type: str, cpu_threads: int):
    """The loaded model named `name` that `tr` holds, for its sentences or its live line, built as one asked for now would
    be (the same precision and threads), or None."""
    if not isinstance(tr, FasterWhisperTranscriber) or (tr.compute_type, tr.cpu_threads) != (compute_type, max(1, int(cpu_threads))):
        return None
    if tr.model_name == name:
        return tr._model
    if tr.live_name == name and tr._live_model is not None:
        return tr._live_model
    return None


def give_back_memory(delay: float = 0.0) -> None:
    """The memory of a speech model just dropped, given back to the system (after `delay` seconds, for a decode that still
    held it). The C library keeps what was freed for its next allocations: twelve changes of the Speech model took the
    speech service from 1.4 GB to its 5 GB limit with two models loaded, and one trim took it back to 1.2 GB. Nothing
    where the C library is not glibc (the desktop app on Windows and macOS)."""
    import ctypes
    import gc
    if delay:
        time.sleep(delay)
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):
        pass


class RemoteTranscriber:
    """The speech model in a service of its own (server/speech_service.py, SIDENOTE_SPEECH_URL), asked over HTTP: what
    FasterWhisperTranscriber does, with the decoding in another process, container or pod. Built as that one is built,
    by loading the model (POST /load, which fetches it the first time: minutes), and used as that one is, from the speech
    loop's threads (app.py, transcription_worker): its calls are plain blocking ones. The load is asked for and followed
    in the service's /health (speech_service.py), with no request held open for the minutes a first download takes.

    A service that started again has no model: the first call that finds none (409) loads this one's again, once, and is
    asked again. A service that does not answer hears nothing for that call (no spans, no words), said in the log once a
    minute: the speech loop goes on, and hears again when the service is back. One being replaced (`retired`, the panel's
    Speech model loading in another) loads nothing again: its loads took the place of the one chosen."""

    @property
    def available(self) -> bool:
        """Speech to be had: the service answered the last time it was asked. What the server says as `audio` (the Sound
        switch, the Heard card, the Paused band) follows it; always true, they offered speech beside a service that was gone."""
        return self.reachable

    def __init__(self, url: str, model: str = "", load_timeout: float = 1800.0, defer: bool = False):
        import httpx2
        self._httpx = httpx2
        self.url = url.rstrip("/")
        self.wanted = model          # the model this one asked for ("" is the service's own SIDENOTE_WHISPER_MODEL)
        # one connection kept open: the loop asks for the speech spans about twice a second. No proxy: the services talk on
        # their own network, and a proxy set for the agent's CLI would carry the room's speech out of it
        self._http = httpx2.Client(timeout=httpx2.Timeout(10.0, read=120.0), trust_env=False)
        self._load_timeout = load_timeout
        self._reload = threading.Lock()   # one load again at a time, whichever thread found the service without a model
        self._reloading = None            # the thread of the load again a look started (probe), while it runs
        self._said_down = 0.0             # when the log last said the service does not answer
        self._set: dict = {}              # the language and the terms given it, given again to a service that started again
        # whether the service answered the last time it was asked (a call, or probe() when no one speaks): the server says
        # speech is down while it does not, where "on" stood beside a speech container that was gone
        self.reachable = True
        # set by the server while another takes this one's place (app.py, change_speech_model): its model back in a service
        # that started again, asked for while the chosen one loaded, was taken as a later choice and that one dropped
        self.retired = False
        self._said_refused: dict = {}    # when the log last said the service refused, by its status
        # no load again before this: one that failed is not asked for on every call (twice a second while somebody speaks),
        # nor a model back while another loads there
        self._next_reload = self._next_restore = 0.0
        self.last_language = ""
        self.model_name = self.live_name = ""
        self._language = "auto"
        self._load(defer=defer)

    def _load(self, restore: bool = False, defer: bool = False) -> None:
        """This one's model asked for in the service, then followed there until it is in use (speech_service.py: the ask is
        answered at once, the load runs in the service's loader). `restore`: back in a service found without one, which the
        service takes only while no model is in use, loading or asked for; raises _Busy when it did not, and leaves the
        names this one said. `defer`: the server's start, which gives way (Superseded) to a model asked for meanwhile."""
        st = self._ask_load(restore, defer)
        if "wanted" not in st:
            # a speech service of a release before this one (0.14.1), which loads in the request and answers once loaded:
            # what it says is the model in use. In a chart's upgrade the new server meets the old pod first, and took its
            # answer for another model asked for, its start giving up with no speech
            self._take(st)
            if not self.model_name:
                raise RuntimeError("the speech service has no model")
            return
        want = str(st.get("asked") or self.wanted or "")   # the service's name for it ("" is its SIDENOTE_WHISPER_MODEL)
        if restore and not (st.get("available") and st.get("model") == self.model_name) \
                and st.get("wanted") != self.model_name:
            raise _Busy(f"another speech model is in use or loading there "
                        f"({st.get('loading') or st.get('wanted') or st.get('model') or 'none'})")
        if defer and st.get("wanted") != want:   # another one asked for: even with this one in use now, it goes
            raise Superseded("a model chosen meanwhile was asked for there")
        st = self._follow(want, st, restore, defer)
        self._take(st)
        if not self.model_name:
            raise RuntimeError("the speech service has no model")

    def _ask_load(self, restore: bool, defer: bool = False) -> dict:
        """POST /load, and the health it answers with. The service may still be starting beside the server (compose starts
        the two together, Kubernetes in any order): not answering yet is waited for, REACH_WAIT at most; a refusal is not."""
        until = time.monotonic() + REACH_WAIT
        while True:
            try:
                # A service of the release before (0.14.1) loads in the request and answers once loaded, minutes for a
                # first download: its answer is waited for as long as a load may take. Given ASK_WAIT, the ask was sent
                # again every 12 s until REACH_WAIT, and a longer load failed and was then loaded there all the same
                read = self._load_timeout if self._loads_in_request() else ASK_WAIT
                r = self._http.post(f"{self.url}/load", json={"model": self.wanted, "restore": restore, "defer": defer},
                                    timeout=self._httpx.Timeout(10.0, read=read))
                break
            except self._httpx.TransportError as exc:
                # not answering: said as down meanwhile, where a reload's service gone again was said as on for minutes
                self.reachable = False
                if time.monotonic() > until:
                    raise ServiceDown(f"the speech service at {self.url} does not answer ({type(exc).__name__})") from exc
                time.sleep(2)
        self.reachable = True   # it answered: a refusal is a model that cannot be had, not a service gone
        if r.status_code >= 400:
            raise RuntimeError(_said(r) or f"the speech service could not load {self.wanted or 'its model'}")
        return r.json()

    def _loads_in_request(self) -> bool:
        """A speech service of the release before this one (0.14.1), which has no `wanted` in its health."""
        r = self._http.get(f"{self.url}/health", timeout=self._httpx.Timeout(5.0))
        try:
            st = r.json()
        except ValueError:   # not its health: asked as this release's
            return False
        return r.status_code == 200 and isinstance(st, dict) and "wanted" not in st

    def _follow(self, want: str, st: dict, restore: bool, defer: bool = False) -> dict:
        """The load of `want` followed in /health until it is in use. Raises with the service's own reason when it failed,
        Superseded when a later model was asked for there, past the load's time limit, and ServiceDown when the service
        has not answered for REACH_WAIT. A service that started again meanwhile (nothing in use, loading or asked for) lost
        the ask: it is asked again, where a load held in one request was lost with the request."""
        began, gone, again = time.monotonic(), None, 0
        while True:
            if st.get("available") and st.get("model") == want and st.get("loading") != want:
                return st
            if want and st.get("failed") == want:
                raise RuntimeError(st.get("error") or f"{want} did not load")
            if not st.get("wanted") and not st.get("loading") and not st.get("available"):
                if again >= 3:
                    raise RuntimeError("the speech service started again three times while it loaded")
                again += 1
                st = self._ask_load(restore, defer)
                continue
            if st.get("wanted") != want:
                raise Superseded("a later model was asked for")
            if time.monotonic() - began > self._load_timeout:
                raise RuntimeError(f"{want} did not load in {self._load_timeout / 60:.0f} minutes")
            time.sleep(LOAD_POLL)
            try:
                r = self._http.get(f"{self.url}/health", timeout=self._httpx.Timeout(5.0))
                got = r.json() if r.status_code == 200 else None
            except (self._httpx.HTTPError, ValueError):
                got = None
            if not isinstance(got, dict):   # not answering: waited for, as a service starting again is
                gone = gone or time.monotonic()
                self.reachable = False   # and said as down meanwhile (the panels, through speech_watch)
                if time.monotonic() - gone > REACH_WAIT:
                    raise ServiceDown(f"the speech service at {self.url} stopped answering while {want} loaded")
                continue
            gone, st = None, got
            self.reachable = True

    def _take(self, st: dict) -> None:
        """What the service says it runs: the names the panel and Maintenance show, and the language chosen."""
        self.model_name = str(st.get("model") or "")
        self.live_name = str(st.get("live_model") or self.model_name)
        self._language = str(st.get("language") or "auto")

    def _ask(self, method: str, path: str, empty, **kw):
        """One call, and what it answers as JSON; `empty` when the service does not answer. A service with no model (it
        started again) gets this one's again, and is asked once more."""
        for attempt in (1, 2):
            try:
                r = self._http.request(method, f"{self.url}{path}", **kw)
            except self._httpx.HTTPError as exc:   # not there (starting again, stopped): no speech this time
                self._gone(exc)
                return empty
            self.reachable = True
            if r.status_code == 409 and attempt == 1:   # started again, with no model: this one's, then the call again
                if self.retired or not self._reload_model(restore=True):
                    return empty
                continue
            if r.status_code >= 400:
                # once a minute for each status: one that refused every call wrote a line a second while somebody spoke
                if time.monotonic() - self._said_refused.get(r.status_code, -1e9) > 60:
                    self._said_refused[r.status_code] = time.monotonic()
                    log.warning("the speech service refused %s %s (%s %s)", method, path, r.status_code, _said(r)[:120])
                return empty
            return r.json()
        return empty

    @property
    def language(self) -> str:
        return self._language

    @language.setter
    def language(self, value: str) -> None:
        self._set["language"] = value
        got = self._ask("PUT", "/language", None, json={"value": value})
        self._language = str((got or {}).get("language") or value)

    def _gone(self, exc) -> None:
        """The service did not answer: said as down, and in the log once a minute."""
        self.reachable = False
        if time.monotonic() - self._said_down > 60:
            self._said_down = time.monotonic()
            log.warning("the speech service does not answer (%s): nothing is heard until it does", type(exc).__name__)

    def _reload_model(self, restore: bool = True) -> bool:
        """This one's model loaded again, in a service that started again (`restore`) or one that runs another (probe),
        with the language and the terms the server had set on it, which a model loaded there does not hold. False when it
        could not be had."""
        if time.monotonic() < (self._next_restore if restore else 0.0) or time.monotonic() < self._next_reload:
            return False
        with self._reload:
            # replaced since it was found without its model (the look's load runs in a thread of its own, a moment later):
            # asked for now, it would take the place of the model chosen in the panel, which another client loads there
            if self.retired:
                return False
            try:
                self._load(restore)
                if "language" in self._set:
                    r = self._http.put(f"{self.url}/language", json={"value": self._set["language"]})
                    # and said as the language here: _take had put the service's own, so the server said auto while
                    # the model had the pinned one again
                    self._language = str((r.json() if r.status_code == 200 else {}).get("language") or self._set["language"])
                if "hints" in self._set:
                    self._http.put(f"{self.url}/hints", json=self._set["hints"])
                return True
            except _Busy as exc:   # the panel's choice loads there: it brings a model, and this one is being replaced
                log.debug("speech model not loaded again: %s", exc)
                self._next_restore = time.monotonic() + 2
                return False
            except Exception as exc:
                log.warning("the speech service could not load %s again (%s)", self.wanted or "its model", exc)
                self._next_reload = time.monotonic() + 30
                return False

    def probe(self) -> None:
        """The service's /health, asked while no one speaks (nothing else asks it then): one that is gone is said as down,
        and one that started again with no model gets this one's back before the next sentence, not with it."""
        try:
            r = self._http.get(f"{self.url}/health", timeout=self._httpx.Timeout(3.0))
            st = r.json() if r.status_code == 200 else None
        except (self._httpx.HTTPError, ValueError) as exc:
            self._gone(exc)
            return
        if not isinstance(st, dict):
            self.reachable = False
            return
        self.reachable = True
        # another takes this one's place, a load there settles what it runs, or this one's own load there is followed still
        if self.retired or st.get("loading") or (self._reloading is not None and self._reloading.is_alive()):
            return
        if not st.get("available"):
            self._reload_soon(restore=True)
        elif self.model_name and st.get("model") != self.model_name:
            # It runs another model than the server says: a load the server gave up waiting for (a download slower than
            # the load's time limit), finished there after all. The server put its choice back; the service follows it
            log.warning("the speech service runs %s where the server uses %s: loading %s there again",
                        str(st.get("model"))[:60], self.model_name, self.model_name)
            self._reload_soon(restore=False)

    def _reload_soon(self, restore: bool) -> None:
        """_reload_model in a thread of its own: the look (speech_watch) goes on telling the panels what speech is while the
        load is followed there, minutes for a first download. It waited for the load, and said "on" all along about a
        service that went away again meanwhile."""
        self._reloading = threading.Thread(target=self._reload_model, kwargs={"restore": restore}, daemon=True,
                                           name="speech-reload")
        self._reloading.start()

    def set_hints(self, hint, extra=()) -> None:
        self._set["hints"] = {"hint": hint, "extra": list(extra or ())}
        self._ask("PUT", "/hints", None, json=self._set["hints"])

    def speech_segments(self, pcm_bytes: bytes, sample_rate: int) -> list[tuple[int, int]]:
        got = self._ask("POST", "/segments", None, params={"sr": int(sample_rate)}, content=pcm_bytes)
        return [(int(s), int(e)) for s, e in (got or {}).get("spans", [])]

    def transcribe(self, pcm_bytes: bytes, sample_rate: int, live: bool = False) -> str:
        got = self._ask("POST", "/transcribe", None, params={"sr": int(sample_rate), "live": int(bool(live))},
                        content=pcm_bytes)
        if not got:
            return ""
        self.last_language = str(got.get("last_language") or "")
        return str(got.get("text") or "")

    def transcribe_live(self, pcm_bytes: bytes, sample_rate: int) -> str:
        return self.transcribe(pcm_bytes, sample_rate, live=True)

    def close(self) -> None:
        self._http.close()


def _said(r) -> str:
    """The service's own words for a refusal (FastAPI's detail), or its body."""
    try:
        body = r.json()
        return str(body.get("detail") or body) if isinstance(body, dict) else str(body)
    except ValueError:
        return r.text[:200]


def live_model(cfg, chosen: str) -> str:
    """The model that reads the live line beside `chosen`: SIDENOTE_WHISPER_LIVE_MODEL (small), or `chosen` itself when that
    is no heavier, or a folder or a name this list does not know, which is taken as it is (one model for both)."""
    live = getattr(cfg, "whisper_live_model", "") or ""
    if not live or chosen not in SIZES or live not in SIZES or SIZES.index(chosen) <= SIZES.index(live):
        return chosen
    return live


def make_transcriber(cfg, model: str = "", reuse=None, strict: bool = False,
                     defer: bool = False) -> "NullTranscriber | FasterWhisperTranscriber | RemoteTranscriber":
    """The speech model: `model` when it is named (the panel's choice), else the one the environment names. One not
    downloaded yet is fetched by faster-whisper on the way. `reuse`: the model it replaces, whose models it may share.
    `strict`: a model that cannot load raises with its reason under SIDENOTE_TRANSCRIBER=auto too (the speech service,
    which says why), where auto gives the stand-in that hears nothing. `defer`: the server's start, which in the speech
    service gives way to a model chosen meanwhile (RemoteTranscriber; raises Superseded)."""
    if not cfg.audio_enabled or cfg.transcriber == "null":
        return NullTranscriber()
    if getattr(cfg, "speech_url", ""):   # the speech service: its model, loaded there (fetched there the first time)
        return RemoteTranscriber(cfg.speech_url, model, defer=defer)
    if cfg.transcriber in ("auto", "faster-whisper"):
        try:
            chosen = model or cfg.whisper_model
            return FasterWhisperTranscriber(chosen, cfg.whisper_compute, cfg.speech_lang, cfg.whisper_hint,
                                            getattr(cfg, "whisper_threads", 4), live_model(cfg, chosen), reuse=reuse)
        except Exception as exc:  # pragma: no cover - env dependent
            if cfg.transcriber == "faster-whisper" or strict:
                raise
            log.warning("faster-whisper unavailable (%s); transcription disabled", exc)
            return NullTranscriber()
    return NullTranscriber()
