"""
SynthWise 全局配置管理
所有配置通过环境变量注入，禁止硬编码
"""
import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """应用全局配置"""

    # ========== SiliconFlow LLM 配置 ==========
    siliconflow_api_key: str = ""
    siliconflow_base_url: str = "https://api.siliconflow.cn/v1"
    siliconflow_model: str = "deepseek-ai/DeepSeek-V3"

    # ========== 音频合成配置 ==========
    sample_rate: int = 44100        # 采样率 (Hz)
    bit_depth: int = 16             # 位深 (bit)
    audio_duration: int = 5         # 音频时长 (秒)
    audio_channels: int = 1         # 声道数 (单声道)

    # ========== 服务配置 ==========
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False
    max_concurrent_tasks: int = 10  # 最大并发任务数
    agent_timeout: int = 30         # Agent 执行超时 (秒)

    # ========== 日志配置 ==========
    log_level: str = "INFO"
    log_dir: str = "logs"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        import os
        # 同步设置 OPENAI_API_KEY 环境变量（LangChain/openai 库需要）
        if self.siliconflow_api_key:
            os.environ["OPENAI_API_KEY"] = self.siliconflow_api_key

    @property
    def llm_kwargs(self) -> dict:
        """获取 LLM 初始化参数"""
        return {
            "model": self.siliconflow_model,
            "openai_api_key": self.siliconflow_api_key,
            "openai_api_base": self.siliconflow_base_url,
            "temperature": 0.1,         # 低温度保证输出一致性
            "max_tokens": 2048,
        }

    @property
    def audio_meta(self) -> dict:
        """获取音频元数据"""
        return {
            "sample_rate": self.sample_rate,
            "bit_depth": self.bit_depth,
            "duration": self.audio_duration,
            "channels": self.audio_channels,
        }


# 全局单例
settings = Settings()