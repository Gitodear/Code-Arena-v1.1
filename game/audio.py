import array
import math
import pygame


class SoundEngine:
    """Zero-dependency procedural cozy SFX + gentle pentatonic BGM loop using pygame.mixer."""

    def __init__(self):
        self.enabled = True
        self.bgm_enabled = True
        self.available = False
        self._sounds = {}
        self._bgm_sound = None
        self._bgm_channel = None
        self._init_mixer()

    def _init_mixer(self):
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self.available = True
            self._build_sounds()
            self._build_bgm()
            self._start_bgm()
        except Exception:
            self.available = False

    def _synth(self, notes, volume=0.22, wave="sine"):
        sr = 22050
        samples = array.array("h")
        for f0, f1, dur in notes:
            n = max(1, int(sr * dur))
            phase = 0.0
            for i in range(n):
                t = i / n
                freq = f0 + (f1 - f0) * t
                env = min(1.0, i / max(1, int(sr * 0.008))) * ((1.0 - t) ** 1.4)
                phase += 2.0 * math.pi * freq / sr
                if wave == "triangle":
                    val = 2.0 * abs(2.0 * ((phase / (2.0 * math.pi)) % 1.0) - 1.0) - 1.0
                else:
                    val = math.sin(phase)
                samples.append(int(max(-1.0, min(1.0, val * env * volume)) * 32767))
        return pygame.mixer.Sound(buffer=samples.tobytes())

    def _build_sounds(self):
        self._sounds["harvest"] = self._synth([(420, 680, 0.065), (680, 880, 0.06)], volume=0.19, wave="sine")
        self._sounds["coin"] = self._synth([(1174, 1568, 0.065)], volume=0.11, wave="sine")
        self._sounds["plant"] = self._synth([(260, 180, 0.055)], volume=0.16, wave="triangle")
        self._sounds["water"] = self._synth([(340, 560, 0.05), (480, 320, 0.06)], volume=0.14, wave="sine")
        self._sounds["weed"] = self._synth([(220, 310, 0.05)], volume=0.15, wave="triangle")
        self._sounds["crow"] = self._synth([(620, 420, 0.06), (560, 380, 0.06)], volume=0.18, wave="triangle")
        self._sounds["golden"] = self._synth([
            (784, 784, 0.055), (988, 988, 0.055), (1175, 1175, 0.06), (1568, 1568, 0.16)
        ], volume=0.22, wave="sine")
        self._sounds["upgrade"] = self._synth([
            (523, 523, 0.07), (659, 659, 0.07), (784, 784, 0.08), (1046, 1046, 0.16)
        ], volume=0.22, wave="sine")
        self._sounds["order"] = self._synth([
            (587, 587, 0.065), (740, 740, 0.065), (880, 880, 0.075), (1174, 1174, 0.18)
        ], volume=0.24, wave="sine")
        self._sounds["error"] = self._synth([(190, 130, 0.11)], volume=0.18, wave="triangle")

    def _build_bgm(self):
        """Synthesize a calm 8-second C-major pentatonic kalimba-like ambient loop."""
        sr = 22050
        # Gentle 16-beat cozy melody (Hz, 0 = rest)
        melody = [
            261.6, 329.6, 392.0, 523.3,
            440.0, 392.0, 329.6, 0.0,
            293.7, 329.6, 392.0, 440.0,
            392.0, 329.6, 261.6, 0.0,
        ]
        bass = [
            130.8, 0.0, 0.0, 0.0,
            174.6, 0.0, 0.0, 0.0,
            146.8, 0.0, 0.0, 0.0,
            196.0, 0.0, 130.8, 0.0,
        ]
        step_dur = 0.48
        step_n = int(sr * step_dur)
        samples = array.array("h")
        for m_f, b_f in zip(melody, bass):
            for i in range(step_n):
                t = i / step_n
                val = 0.0
                if m_f > 0:
                    env = min(1.0, i / 180.0) * math.exp(-t * 3.8)
                    val += math.sin(2.0 * math.pi * m_f * (i / sr)) * env * 0.065
                    val += math.sin(4.0 * math.pi * m_f * (i / sr)) * env * 0.018
                if b_f > 0:
                    benv = min(1.0, i / 300.0) * math.exp(-t * 2.2)
                    val += math.sin(2.0 * math.pi * b_f * (i / sr)) * benv * 0.055
                samples.append(int(max(-1.0, min(1.0, val)) * 32767))
        self._bgm_sound = pygame.mixer.Sound(buffer=samples.tobytes())

    def _start_bgm(self):
        if self.available and self.bgm_enabled and self._bgm_sound is not None:
            try:
                self._bgm_channel = self._bgm_sound.play(loops=-1)
            except Exception:
                self._bgm_channel = None

    def toggle(self):
        self.enabled = not self.enabled
        return self.enabled

    def toggle_bgm(self):
        self.bgm_enabled = not self.bgm_enabled
        if not self.available:
            return self.bgm_enabled
        try:
            if self.bgm_enabled:
                self._start_bgm()
            elif self._bgm_channel is not None:
                self._bgm_channel.stop()
        except Exception:
            pass
        return self.bgm_enabled

    def play(self, name):
        if not (self.enabled and self.available):
            return
        snd = self._sounds.get(name)
        if snd is not None:
            try:
                snd.play()
            except Exception:
                pass


sfx = SoundEngine()
