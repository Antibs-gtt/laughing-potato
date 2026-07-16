"""
SynthWise DSP 音频合成引擎
基于 numpy + wave 标准库实现：
  - VCO (压控振荡器): 正弦波 + 动态谐波结构
  - VCF (压控滤波器): LPF/HPF/BPF (频域FFT滤波，共振明显可感知)
  - VCA (压控放大器): ADSR 包络
  - LFO 调制: 真实 FM 频率调制 (颤音效果)
  - 效果器: 多级梳状混响
"""
import io
import base64
import hashlib
import numpy as np
from typing import Optional
from app.core.config import settings


class Synthesizer:
    """
    音频合成器
    输出: 44.1kHz / 16bit / 单声道 / PCM WAV / 5秒
    """

    def __init__(self):
        self.sample_rate: int = settings.sample_rate
        self.duration: int = settings.audio_duration
        self.num_samples: int = self.sample_rate * self.duration

    def synthesize(
        self,
        filter_params: dict,
        adsr_params: dict,
        lfo_params: dict,
        effects: list[dict],
    ) -> tuple[Optional[str], dict]:
        """
        主合成入口

        Args:
            filter_params: {"type": "LPF", "cutoff_freq": 3200, "resonance": 0.7}
            adsr_params: {"attack": 10, "decay": 200, "sustain": -6, "release": 500}
            lfo_params: {"rate": 6, "depth": 25, "waveform": "sine"}
            effects: [{"type": "reverb", "room": "medium", "decay": 2.0}]

        Returns:
            (audio_base64, audio_meta)
        """
        try:
            # 从所有参数生成确定性种子，确保不同参数 → 不同音色
            seed_data = (
                str(filter_params) + str(adsr_params) +
                str(lfo_params) + str(effects)
            )
            seed_hash = hashlib.md5(seed_data.encode()).digest()
            seed = int.from_bytes(seed_hash[:4], 'big') / 0xFFFFFFFF

            # 1. 生成基础波形 (VCO) — 根据参数动态调整
            audio = self._generate_oscillator(filter_params, adsr_params, lfo_params, effects, seed)

            # 2. 应用 LFO 频率调制
            if lfo_params.get("depth", 0) > 0:
                audio = self._apply_lfo_fm(audio, lfo_params)

            # 3. 应用滤波器 (VCF)
            audio = self._apply_filter(audio, filter_params)

            # 4. 应用 ADSR 包络 (VCA)
            audio = self._apply_adsr(audio, adsr_params)

            # 5. 应用效果器
            for effect in effects:
                if effect.get("type") == "reverb":
                    audio = self._apply_reverb(audio, effect)

            # 6. 最终归一化 + 限制到 ~90% 满幅（够响且不爆音）
            peak = np.max(np.abs(audio))
            if peak > 0:
                target_peak = 0.92
                audio = audio / peak * target_peak
            audio = np.clip(audio, -1.0, 1.0)

            # 7. 编码为 WAV Base64
            audio_base64 = self._encode_wav_base64(audio)

            return audio_base64, settings.audio_meta

        except Exception as e:
            return None, {
                **settings.audio_meta,
                "error": str(e),
            }

    # ==================== VCO: 振荡器 ====================

    def _generate_oscillator(
        self,
        filter_params: dict,
        adsr_params: dict,
        lfo_params: dict,
        effects: list,
        seed: float,
    ) -> np.ndarray:
        """
        动态生成波形 — 核心差异化引擎

        不同参数组合产生不同的：
        - 基频
        - 谐波结构
        - 音色特征
        """
        t = np.linspace(0, self.duration, self.num_samples, endpoint=False)

        # === 根据参数决定基频 ===
        adsr = adsr_params
        attack = adsr.get("attack", 10)
        decay = adsr.get("decay", 200)
        release = adsr.get("release", 500)

        # 基频范围：C2(65Hz) ~ C7(2093Hz)
        base_freq = 220.0  # A3 默认

        # 用 ADSR 特征调节基频
        # 快速起音+短释音 → 打击乐感 → 偏高音
        if attack <= 10 and release <= 400:
            base_freq = 440.0 + seed * 220  # A4 ~ E5
        # 慢起音+长释音 → 铺底/氛围 → 中低频
        elif attack >= 15 and release >= 800:
            base_freq = 130.0 + seed * 110  # C3 ~ A3
        # 极快起音 → 贝斯类 → 低频
        elif attack <= 5 and decay <= 150:
            base_freq = 65.0 + seed * 65   # C2 ~ C3

        # 滤波器类型进一步调整
        ftype = filter_params.get("type", "LPF")
        cutoff = filter_params.get("cutoff_freq", 3200)
        if ftype == "HPF":
            base_freq *= 1.5
        elif ftype == "BPF":
            base_freq *= 2.0
        elif ftype == "LPF" and cutoff <= 2000:
            base_freq *= 0.75  # 暗色更低

        # === 根据参数决定谐波结构 ===
        # 谐波级数和振幅因不同参数组而异
        num_harmonics = 8
        harmonics = np.zeros(num_harmonics)

        # 基础的谐波衰减模式
        for h in range(num_harmonics):
            harmonics[h] = 1.0 / (h + 1)

        # 不同的 ADSR 特征 → 不同的谐波配方
        if attack <= 5 and release <= 300:
            # 打击/粗粝: 强调奇次谐波（方波感）
            for h in range(num_harmonics):
                if h % 2 == 0:
                    harmonics[h] = 1.0 / (h + 1) * 1.3
                else:
                    harmonics[h] = 1.0 / (h + 1) * 0.4

        elif attack >= 15 and release >= 1000:
            # 厚重/铺底: 基频为主，谐波快速衰减
            for h in range(num_harmonics):
                harmonics[h] = 1.0 / (2 ** (h + 1))

        elif attack <= 10 and release >= 1000:
            # 钢琴类: 丰富的谐波 + 逐渐衰减
            for h in range(num_harmonics):
                harmonics[h] = 1.0 / (h + 1) * np.exp(-h * 0.15)

        # 失谐叠加实现"厚重"感
        detune_amount = 0
        if abs(adsr.get("sustain", -6) + 3) < 4:
            detune_amount = 0.004 + seed * 0.008

        # === 合成波形 ===
        audio = np.zeros(self.num_samples, dtype=np.float64)
        for h in range(num_harmonics):
            if harmonics[h] < 0.01:
                continue
            harmonic_freq = base_freq * (h + 1)
            # 失谐
            detune = 1.0 + detune_amount * (seed * 2 - 1) * (h + 1) * 0.5
            audio += harmonics[h] * np.sin(2 * np.pi * harmonic_freq * detune * t)

        # === 音高微变化（模拟自然乐器的不完美） ===
        if seed > 0.5:
            vibrato_micro = 1.0 + 0.002 * np.sin(2 * np.pi * 4.5 * t)
            # 通过重采样模拟微小音高变化
            phase_micro = np.cumsum(vibrato_micro) / self.sample_rate
            audio = np.interp(
                np.linspace(0, phase_micro[-1], self.num_samples),
                phase_micro,
                audio,
                period=self.num_samples,
            )

        return audio.astype(np.float64)

    # ==================== LFO 调频 ====================

    def _apply_lfo_fm(self, audio: np.ndarray, lfo_params: dict) -> np.ndarray:
        """
        真实的 FM 频率调制 — 可明显感知的颤音

        使用相位累积 + 正弦调制，而非简单的采样点插值
        """
        rate = float(lfo_params.get("rate", 6))
        depth = float(lfo_params.get("depth", 25))

        # 调制深度映射：25% → 半音级音高变化
        # depth=25 → 约 ±0.5 半音的频率偏移
        semitone_shift = (depth / 50.0)  # 0~30% → 0~0.6 半音

        t = np.linspace(0, self.duration, self.num_samples, endpoint=False)

        # FM: 瞬时频率 = base_freq * (1 + depth_mod * sin(2π·rate·t))
        # 通过相位累积实现
        freq_ratio = 1.0 + semitone_shift * np.sin(2 * np.pi * rate * t)
        phase = np.cumsum(freq_ratio) / self.sample_rate
        phase_normalized = phase / phase[-1] * self.duration

        # 用原始波形在新相位上插值
        modulated = np.interp(
            phase_normalized,
            t,
            audio,
            period=self.num_samples,
        )

        return modulated.astype(np.float64)

    # ==================== VCF: 滤波器 ====================

    def _apply_filter(self, audio: np.ndarray, filter_params: dict) -> np.ndarray:
        """频域滤波器 — 共振峰明显可感知"""
        ftype = filter_params.get("type", "LPF")
        cutoff = float(filter_params.get("cutoff_freq", 3200))
        resonance = float(filter_params.get("resonance", 0.5))

        # FFT 变换
        spectrum = np.fft.rfft(audio)
        freqs = np.fft.rfftfreq(self.num_samples, 1.0 / self.sample_rate)

        if ftype == "LPF":
            # 低通：陡峭的四阶 Butterworth 风格
            response = 1.0 / np.sqrt(1.0 + (freqs / cutoff) ** 8)
            # 共振峰 — 增强到明显可感知
            res_boost = (
                resonance * 1.8 *
                np.exp(-((freqs - cutoff * 0.75) ** 2) / (cutoff * 0.08) ** 2)
            )
            response = np.clip(response + res_boost, 0, 2.5)

        elif ftype == "HPF":
            response = 1.0 / np.sqrt(1.0 + (cutoff / (freqs + 1e-8)) ** 8)
            res_boost = (
                resonance * 1.8 *
                np.exp(-((freqs - cutoff * 1.3) ** 2) / (cutoff * 0.08) ** 2)
            )
            response = np.clip(response + res_boost, 0, 2.5)

        elif ftype == "BPF":
            # 带通：明显收窄
            q = 1.0 + resonance * 4.0  # Q 值随共振增大
            bw = cutoff / q
            response = np.exp(-((freqs - cutoff) ** 2) / (2 * bw ** 2))
            response = np.clip(response * (1.0 + resonance * 2.0), 0, 3.0)

        else:
            response = np.ones_like(freqs)

        # 应用滤波
        filtered = np.fft.irfft(spectrum * response, n=self.num_samples)

        # ★ 移除中间归一化 — 保持动态范围
        return filtered.astype(np.float64)

    # ==================== VCA: ADSR 包络 ====================

    def _apply_adsr(self, audio: np.ndarray, adsr_params: dict) -> np.ndarray:
        """
        ADSR 包络 — 指数曲线比线性更自然
        """
        attack_ms = float(adsr_params.get("attack", 10))
        decay_ms = float(adsr_params.get("decay", 200))
        sustain_db = float(adsr_params.get("sustain", -6.0))
        release_ms = float(adsr_params.get("release", 500))

        attack_s = attack_ms / 1000.0
        decay_s = decay_ms / 1000.0
        release_s = release_ms / 1000.0

        # sustain 转线性
        sustain_linear = 10 ** (sustain_db / 20.0)

        # 分配时长
        total = self.duration
        attack_s = min(attack_s, total * 0.2)
        release_s = min(release_s, total * 0.4)
        decay_s = min(decay_s, total * 0.3)
        sustain_s = max(total - attack_s - decay_s - release_s, 0.05)

        # 生成包络
        envelope = np.zeros(self.num_samples, dtype=np.float64)

        a_end = int(attack_s * self.sample_rate)
        d_end = a_end + int(decay_s * self.sample_rate)
        s_end = d_end + int(sustain_s * self.sample_rate)

        # Attack: 指数曲线 (更自然的起音)
        if a_end > 1:
            envelope[:a_end] = (np.linspace(0, 1, a_end)) ** 0.5

        # Decay: 指数衰减到 sustain
        if d_end > a_end:
            envelope[a_end:d_end] = 1.0 - (1.0 - sustain_linear) * (
                np.linspace(0, 1, d_end - a_end)
            ) ** 0.5

        # Sustain
        if s_end > d_end:
            envelope[d_end:s_end] = sustain_linear

        # Release: 指数衰减
        if s_end < self.num_samples:
            r_len = self.num_samples - s_end
            envelope[s_end:] = sustain_linear * (1.0 - (np.linspace(0, 1, r_len)) ** 2.0)

        return (audio * envelope).astype(np.float64)

    # ==================== 效果器: 混响 ====================

    def _apply_reverb(self, audio: np.ndarray, effect: dict) -> np.ndarray:
        """多级梳状混响 — 房间差异明显可感知"""
        decay = float(effect.get("decay", 2.0))
        room = effect.get("room", "medium")

        room_config = {
            "small": {
                "delays_ms": [25, 35, 45, 55],
                "gains": [0.25, 0.18, 0.12, 0.07],
            },
            "medium": {
                "delays_ms": [40, 65, 90, 115],
                "gains": [0.35, 0.25, 0.15, 0.08],
            },
            "large": {
                "delays_ms": [60, 110, 160, 220, 290],
                "gains": [0.40, 0.30, 0.20, 0.12, 0.06],
            },
        }
        cfg = room_config.get(room, room_config["medium"])

        # decay 缩放增益
        decay_scale = decay / 2.0
        gains = [min(g * decay_scale, 0.65) for g in cfg["gains"]]

        output = audio.copy()

        for delay_ms, gain in zip(cfg["delays_ms"], gains):
            delay_samp = int(delay_ms / 1000.0 * self.sample_rate)
            if delay_samp < self.num_samples:
                # 多级反馈
                feedback = output.copy()
                for _ in range(3):
                    if delay_samp < self.num_samples:
                        feedback[delay_samp:] += gain * output[:self.num_samples - delay_samp]
                        gain *= 0.5
                output = feedback

        # 干湿混合
        wet_mix = {"small": 0.25, "medium": 0.35, "large": 0.50}
        wet = wet_mix.get(room, 0.35)
        output = (1 - wet) * audio + wet * output

        # ★ 移除中间归一化
        return output.astype(np.float64)

    # ==================== WAV 编码 ====================

    def _encode_wav_base64(self, audio: np.ndarray) -> str:
        """将音频数据编码为 WAV Base64 字符串"""
        import wave

        # 转换为 16bit PCM
        audio_int16 = (audio * 32767).astype(np.int16)

        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(self.sample_rate)
            wf.writeframes(audio_int16.tobytes())

        buffer.seek(0)
        return base64.b64encode(buffer.read()).decode("utf-8")


# 全局单例
synthesizer = Synthesizer()