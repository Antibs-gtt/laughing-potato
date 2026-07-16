"""
音频合成工具 (LangChain BaseTool)
Agent 调用此工具将 DSP 参数合成为 WAV 音频
"""
from langchain.tools import BaseTool
from typing import Optional
from app.dsp.synthesizer import synthesizer


class AudioSynthesizerTool(BaseTool):
    """Audio Synthesizer Tool - DSP 参数 → 音频生成"""

    name: str = "audio_synthesizer"
    description: str = (
        "根据 DSP 参数合成 5 秒 WAV 试听音频。"
        "输入参数: filter (滤波器类型/截止频率/共振), "
        "adsr (起音/衰减/保持/释音), "
        "lfo (频率/深度/波形), "
        "effects (效果器列表)。"
        "返回 Base64 编码的 WAV 音频和元数据。"
        "调用时机: 每次音色生成请求必须调用。"
    )

    def _run(
        self,
        filter_params: dict = None,
        adsr_params: dict = None,
        lfo_params: dict = None,
        effects: list = None,
    ) -> dict:
        """同步执行"""
        return self._execute(filter_params, adsr_params, lfo_params, effects)

    async def _arun(
        self,
        filter_params: dict = None,
        adsr_params: dict = None,
        lfo_params: dict = None,
        effects: list = None,
    ) -> dict:
        """异步执行（优先使用）"""
        return self._execute(filter_params, adsr_params, lfo_params, effects)

    def _execute(
        self,
        filter_params: dict = None,
        adsr_params: dict = None,
        lfo_params: dict = None,
        effects: list = None,
    ) -> dict:
        """统一执行逻辑"""
        filter_params = filter_params or {"type": "LPF", "cutoff_freq": 3200, "resonance": 0.5}
        adsr_params = adsr_params or {"attack": 10, "decay": 200, "sustain": -6, "release": 500}
        lfo_params = lfo_params or {"rate": 6, "depth": 20, "waveform": "sine"}
        effects = effects or []

        audio_base64, meta = synthesizer.synthesize(
            filter_params=filter_params,
            adsr_params=adsr_params,
            lfo_params=lfo_params,
            effects=effects,
        )

        return {
            "audio_base64": audio_base64,
            "audio_meta": meta,
            "success": audio_base64 is not None,
        }