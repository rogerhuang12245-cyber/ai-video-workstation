"""未来的本地或远程生成适配器。尚未提供实现。"""
from pathlib import Path
from typing import Protocol


class VideoGenerator(Protocol):
    def generate(self, prompt: str, seconds: float) -> Path: ...


class SpeechGenerator(Protocol):
    def synthesize(self, text: str, voice: str) -> Path: ...


class AvatarGenerator(Protocol):
    def animate(self, portrait: Path, speech: Path) -> Path: ...
