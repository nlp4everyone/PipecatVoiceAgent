"""``[happy]``-style expression tags: kept out of speech, sent to the client.

The LLM prefixes sentences with a tag from ``EXPRESSION_TAGS`` (see
``config/prompts.py``). ``attach_expression_tags`` wires a TTS service so each tag
is removed from what is spoken and shown, and reaches the client as an RTVI server
message when its sentence starts playing. ``ExpressionTagParser`` does the
stripping; it buffers a possible tag across chunks ("[", "hap", "py]") so it also
works on streamed text, and ``split_tags`` is its whole-string form.
"""

from dataclasses import dataclass

import pipecat.processors.frameworks.rtvi.models as RTVI
from loguru import logger
from pipecat.frames.frames import (
    AggregatedTextFrame,
    Frame,
    OutputTransportMessageFrame,
    TTSTextFrame,
)
from pipecat.processors.frame_processor import FrameDirection
from pipecat.services.tts_service import TTSService
from pipecat.utils.text.base_text_filter import BaseTextFilter

from voice_agent.config.prompts import EXPRESSION_TAGS

# `data.type` of the RTVI server message the client listens for.
EXPRESSION_MESSAGE_TYPE = "avatar-expression"

# Longest bracketed run that may still be a tag. Anything longer is plain text.
_MAX_TAG_LEN = 24


def _is_tag_char(ch: str) -> bool:
    return ch.isalpha() or ch in " _-"


@dataclass(frozen=True)
class Tag:
    """A known expression tag found in the stream."""

    name: str


Segment = str | Tag


class ExpressionTagParser:
    """Incremental tag stripper. ``feed`` chunks in order, ``flush`` at the end.

    Any short bracketed word is removed from the text, known or not: a made-up
    tag such as ``[vui]`` must not be read aloud. Only known tags are reported.
    """

    def __init__(self, known: tuple[str, ...] = EXPRESSION_TAGS):
        self._known = frozenset(known)
        self.reset()

    def reset(self) -> None:
        self._pending = ""  # "[" plus what followed it, while undecided
        self._skip_space = False  # drop the space that followed a removed tag

    def feed(self, chunk: str) -> list[Segment]:
        """Return this chunk as ordered segments: text to speak and known tags."""
        segments: list[Segment] = []
        out: list[str] = []

        def close_text() -> None:
            if out:
                segments.append("".join(out))
                out.clear()

        for ch in chunk:
            if self._pending:
                if ch == "]":
                    name = self._pending[1:].strip().lower()
                    self._pending = ""
                    if name:
                        if name in self._known:
                            close_text()
                            segments.append(Tag(name))
                        self._skip_space = True
                    else:
                        out.append("[]")
                elif _is_tag_char(ch) and len(self._pending) < _MAX_TAG_LEN:
                    self._pending += ch
                else:
                    # Not a tag after all: give the buffered text back unchanged.
                    out.append(self._pending)
                    self._pending = ""
                    self._emit(ch, out)
            else:
                self._emit(ch, out)
        close_text()
        return segments

    def flush(self) -> str:
        """End of response: an unfinished "[..." was ordinary text."""
        text, self._pending = self._pending, ""
        return text

    def _emit(self, ch: str, out: list[str]) -> None:
        if ch == "[":
            self._pending = "["
            return
        if self._skip_space and ch == " ":
            self._skip_space = False
            return
        self._skip_space = False
        out.append(ch)


def expression_message(tag: str) -> dict:
    """The RTVI ``server-message`` the client receives for ``tag``."""
    message = RTVI.ServerMessage(data={"type": EXPRESSION_MESSAGE_TYPE, "expression": tag})
    return message.model_dump(exclude_none=True)


def split_tags(text: str) -> tuple[str, list[str]]:
    """Whole-string version of the parser: ``(text without tags, known tags in order)``."""
    parser = ExpressionTagParser()
    segments = parser.feed(text)
    clean = "".join(s for s in segments if isinstance(s, str)) + parser.flush()
    return clean, [s.name for s in segments if isinstance(s, Tag)]


class _SkipTagOnlyText(BaseTextFilter):
    """Blank out text that holds nothing but tags, so TTS skips it entirely.

    Text filters run before TTS opens an audio context, and a blank result ends
    the sentence there. Any later and the provider is asked to say "" (VieNeu
    answers HTTP 400) or Pipecat waits seconds for audio that never comes. Such
    a tag has no sentence to go with, so no message is sent for it either.

    In token streaming a tag may be a token of its own while its sentence is
    still to come, so nothing is dropped there.
    """

    def __init__(self, tts: TTSService):
        self._tts = tts

    async def filter(self, text: str) -> str:
        if self._tts._is_streaming_tokens or split_tags(text)[0].strip():
            return text
        logger.debug(f"Nothing to speak besides tags, skipped: {text!r}")
        return ""


def attach_expression_tags(tts: TTSService) -> None:
    """Tell the client about each tag at the moment its sentence starts playing.

    Tags stay in the text all the way into TTS, so each one travels inside its own
    sentence. ``TTSService`` pushes the sentence's ``AggregatedTextFrame`` in the
    audio queue, just before that sentence's audio; there we strip the tag from the
    frame and push the RTVI message right after it. Sending from before TTS (the
    earlier ``ExpressionTagProcessor``, since removed) cannot do this: TTS queues every sentence of a
    turn in one audio context, so a message queued ahead of the audio is released
    only when the whole turn has played.

    A tag with no words around it (a reply of just "[happy]", or one trailing the
    last sentence) is dropped: see ``_SkipTagOnlyText``.

    Three edits to ``tts``, all instance-level:
    * a text filter, run last, skips text that is only tags;
    * a text transformer removes the tags from the text sent for synthesis;
    * ``push_frame`` is wrapped to strip tags from the frames TTS pushes
      (subtitles, assistant context) and to send the message.
    """

    async def strip(text: str, _aggregation_type) -> str:
        return split_tags(text)[0]

    # No public way to add a filter after construction.
    tts._text_filters = [*tts._text_filters, _SkipTagOnlyText(tts)]
    tts.add_text_transformer(strip, "*")
    push = tts.push_frame

    async def push_frame(frame: Frame, direction: FrameDirection = FrameDirection.DOWNSTREAM):
        if isinstance(frame, AggregatedTextFrame) and frame.will_be_spoken:
            frame.text, tags = split_tags(frame.text)
            await push(frame, direction)
            if not isinstance(frame, TTSTextFrame):  # TTSTextFrame repeats the same sentence
                for name in tags:
                    logger.debug(f"Expression tag at TTS: {name}")
                    await push(
                        OutputTransportMessageFrame(message=expression_message(name)),
                        direction,
                    )
            return
        await push(frame, direction)

    tts.push_frame = push_frame  # type: ignore[method-assign]
