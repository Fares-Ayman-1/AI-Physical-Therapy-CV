"""Feedback manager: one message at a time, most important first, with a cool-down. Optional voice."""
import subprocess
import sys

COOLDOWN_S = 2.5        # a message stays at least this long unless something more important comes
SHOW_S = 2.5            # how long a message stays on screen
REPEAT_GAP_S = 6.0      # the same sentence is not repeated within 6 seconds
PENDING_MAX_S = 2.0     # a waiting message is dropped if it could not be shown within 2 seconds


class Speaker:
    """Speaks English text with the Windows built-in voice (System.Speech) without blocking the video."""

    def __init__(self):
        self.enabled = sys.platform == "win32"
        self._proc = None

    def say(self, text: str):
        if not self.enabled or (self._proc is not None and self._proc.poll() is None):
            return  # still speaking the previous message
        safe = text.replace("'", "''")
        cmd = ("Add-Type -AssemblyName System.Speech; "
               "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Rate = 1; "
               f"$s.Speak('{safe}')")
        self._proc = subprocess.Popen(["powershell", "-NoProfile", "-Command", cmd],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                      creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


class Feedback:
    """
    Call offer() every frame with the new candidate messages: (priority, kind, text).
    - During the cool-down only a MORE important message can replace the one on screen.
    - Otherwise the best candidate waits (up to 2 s) and is shown when the cool-down ends.
    """

    def __init__(self, voice: bool = False):
        self.voice = voice
        self.speaker = Speaker()
        self.text, self.kind, self.priority = "", "info", -1
        self._shown_at = -1e9
        self._pending = None          # ((priority, kind, text), time offered)
        self._history: dict = {}

    def offer(self, candidates: list, now: float):
        if candidates:
            best = max(candidates, key=lambda c: c[0])
            if self._pending is None or best[0] > self._pending[0][0]:
                self._pending = (best, now)
        if self._pending is None:
            return
        (priority, kind, text), since = self._pending
        if now - since > PENDING_MAX_S:
            self._pending = None
            return
        if now - self._shown_at < COOLDOWN_S and priority <= self.priority:
            return  # wait: what is on screen is at least as important
        self._pending = None
        if now - self._history.get(text, -1e9) < REPEAT_GAP_S:
            return
        self.text, self.kind, self.priority, self._shown_at = text, kind, priority, now
        self._history[text] = now
        if self.voice:
            self.speaker.say(text)

    def current(self, now: float):
        if now - self._shown_at <= SHOW_S:
            return self.text, self.kind
        return None, None
