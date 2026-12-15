"""
Fookin Clipped Voiceover Service
Primary: Amazon Polly (neural)
Fallbacks: edge-tts, Windows SAPI, pyttsx3
"""

import asyncio
import platform
import subprocess
import tempfile
from pathlib import Path
from typing import Optional, List
from loguru import logger

from config.settings import settings


class VoiceService:
    def __init__(self):
        self.engine = self._detect_engine()
        logger.info(f"Voice engine selected: {self.engine}")

    def _detect_engine(self) -> str:
        preferred = (settings.VOICE_ENGINE or "auto").lower()
        if preferred != "auto":
            return preferred
        # Auto: Polly if AWS creds, else edge, else windows
        if settings.AWS_ACCESS_KEY_ID or Path.home().joinpath(".aws", "credentials").exists():
            return "polly"
        if platform.system() == "Windows":
            return "windows"
        return "edge"

    async def list_voices(self) -> List[str]:
        if self.engine == "polly":
            return await self._list_polly_voices()
        if self.engine == "windows":
            return await self._list_windows_voices()
        if self.engine == "edge":
            return await self._list_edge_voices()
        return ["default"]

    async def synthesize(
        self,
        text: str,
        output_path: Path,
        voice: Optional[str] = None,
        rate: str = None,
        volume: str = None,
    ) -> Path:
        """
        Generate voiceover audio file from text.
        Returns path to the generated WAV/MP3.
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        voice = voice or settings.DEFAULT_VOICE
        rate = rate or settings.VOICE_RATE
        volume = volume or settings.VOICE_VOLUME

        logger.info(f"Synthesizing voiceover → {output_path.name} (engine={self.engine})")

        if self.engine == "polly":
            await self._synthesize_polly(text, output_path, voice)
        elif self.engine == "windows":
            await self._synthesize_windows(text, output_path, voice, rate)
        elif self.engine == "edge":
            await self._synthesize_edge(text, output_path, voice, rate, volume)
        else:
            await self._synthesize_pyttsx3(text, output_path, voice)

        if not output_path.exists() or output_path.stat().st_size < 100:
            raise RuntimeError(f"Voice synthesis failed – empty output: {output_path}")

        logger.info(f"Voiceover ready: {output_path} ({output_path.stat().st_size} bytes)")
        return output_path

    # ── Windows SAPI ──────────────────────────────────────────────

    async def _synthesize_windows(
        self, text: str, output_path: Path, voice: str, rate: str
    ):
        """
        Uses Windows Speech API via PowerShell.
        Produces WAV.
        """
        # Ensure .wav extension
        if output_path.suffix.lower() != ".wav":
            output_path = output_path.with_suffix(".wav")

        # Escape for PowerShell
        safe_text = text.replace("'", "''").replace('"', '`"')
        safe_path = str(output_path).replace("'", "''")

        ps_script = f"""
Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$synth.SetOutputToWaveFile('{safe_path}')
try {{
    $synth.SelectVoice('{voice}')
}} catch {{
    # fallback to default voice
}}
$synth.Rate = 0
$synth.Speak('{safe_text}')
$synth.Dispose()
"""
        proc = await asyncio.create_subprocess_exec(
            "powershell", "-NoProfile", "-Command", ps_script,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"Windows SAPI failed: {stderr.decode()}")

    async def _list_windows_voices(self) -> List[str]:
        ps = """
Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$synth.GetInstalledVoices() | ForEach-Object { $_.VoiceInfo.Name }
"""
        try:
            proc = await asyncio.create_subprocess_exec(
                "powershell", "-NoProfile", "-Command", ps,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await proc.communicate()
            voices = [v.strip() for v in stdout.decode().splitlines() if v.strip()]
            return voices or ["Microsoft Zira Desktop"]
        except Exception:
            return ["Microsoft Zira Desktop"]

    # ── edge-tts (high quality neural) ────────────────────────────

    async def _synthesize_edge(
        self, text: str, output_path: Path, voice: str, rate: str, volume: str
    ):
        import edge_tts

        # edge-tts prefers .mp3
        if output_path.suffix.lower() not in (".mp3", ".wav"):
            output_path = output_path.with_suffix(".mp3")

        communicate = edge_tts.Communicate(
            text,
            voice=voice,
            rate=rate,
            volume=volume,
        )
        await communicate.save(str(output_path))

    async def _list_edge_voices(self) -> List[str]:
        try:
            import edge_tts
            voices = await edge_tts.list_voices()
            return [v["ShortName"] for v in voices if "en-" in v["ShortName"]]
        except Exception:
            return ["en-US-JennyNeural", "en-US-GuyNeural", "en-GB-SoniaNeural"]

    # ── pyttsx3 fallback ──────────────────────────────────────────

    async def _synthesize_pyttsx3(self, text: str, output_path: Path, voice: str):
        def _run():
            import pyttsx3
            engine = pyttsx3.init()
            if voice:
                try:
                    engine.setProperty("voice", voice)
                except Exception:
                    pass
            engine.save_to_file(text, str(output_path))
            engine.runAndWait()
            engine.stop()

        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _run)


# Global instance
voice_service = VoiceService()
