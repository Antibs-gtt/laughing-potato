"""
SynthWise Pydantic 数据模型
所有请求/响应强制使用结构化校验
"""
from typing import Optional
from pydantic import BaseModel, Field, field_validator


# ========== DSP 参数子结构 ==========
class FilterParams(BaseModel):
    """滤波器参数"""
    type: str = Field(default="LPF", description="滤波器类型: LPF/HPF/BPF")
    cutoff_freq: int = Field(default=3200, ge=100, le=22050, description="截止频率 (Hz)")
    resonance: float = Field(default=0.7, ge=0.0, le=1.0, description="共振系数")


class ADSRParams(BaseModel):
    """ADSR 包络参数"""
    attack: int = Field(default=10, ge=1, le=500, description="起音时间 (ms)")
    decay: int = Field(default=200, ge=10, le=2000, description="衰减时间 (ms)")
    sustain: float = Field(default=-6.0, ge=-20.0, le=0.0, description="保持电平 (dB)")
    release: int = Field(default=500, ge=50, le=5000, description="释音时间 (ms)")


class LFOParams(BaseModel):
    """LFO 调制参数"""
    rate: int = Field(default=6, ge=5, le=7, description="LFO 频率 (Hz)")
    depth: int = Field(default=25, ge=0, le=30, description="调制深度 (%)")
    waveform: str = Field(default="sine", description="LFO 波形")


class EffectParams(BaseModel):
    """效果器参数"""
    type: str = Field(default="reverb", description="效果器类型")
    room: str = Field(default="medium", description="房间大小: small/medium/large")
    decay: float = Field(default=2.0, ge=1.0, le=3.0, description="衰减时间 (s)")


class DSPParameters(BaseModel):
    """完整 DSP 参数结构"""
    filter: FilterParams = Field(default_factory=FilterParams)
    adsr: ADSRParams = Field(default_factory=ADSRParams)
    lfo: LFOParams = Field(default_factory=LFOParams)
    effects: list[EffectParams] = Field(default_factory=list)


# ========== 请求模型 ==========
class GenerateRequest(BaseModel):
    """音色生成请求"""
    prompt_text: str = Field(
        default="",
        min_length=1,
        max_length=200,
        description="音色描述文本"
    )
    task_id: str = Field(
        default="",
        min_length=1,
        description="UUID v4 任务ID（前端生成）"
    )

    @field_validator("prompt_text")
    @classmethod
    def prompt_not_empty(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("请描述您想要的音色，例如：温暖、厚实的低音")
        if len(stripped) < 2:
            raise ValueError("请提供更详细的音色描述，2-200字为宜")
        return stripped


# ========== 响应模型 ==========
class AudioMeta(BaseModel):
    """音频元数据"""
    sample_rate: int = 44100
    bit_depth: int = 16
    duration: int = 5
    channels: int = 1


class GenerateData(BaseModel):
    """生成结果数据"""
    task_id: str = ""
    audio_base64: Optional[str] = None
    audio_meta: AudioMeta = Field(default_factory=AudioMeta)
    dsp_parameters: DSPParameters = Field(default_factory=DSPParameters)
    explanation: str = ""
    signal_flow: str = ""


class GenerateResponse(BaseModel):
    """成功响应"""
    code: int = 200
    msg: str = "success"
    data: GenerateData = Field(default_factory=GenerateData)


class ErrorResponse(BaseModel):
    """错误响应"""
    code: int
    msg: str
    error_detail: str = ""
    task_id: str = ""


# ========== 健康检查模型 ==========
class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str = "ok"
    version: str = "1.0.0"
    service: str = "SynthWise"