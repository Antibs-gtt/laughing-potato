"""
SynthWise AI Agent 编排核心
使用 LangChain + SiliconFlow DeepSeek 实现：
  Step 1: 语义解析 (LLM 提取关键词)
  Step 2: 意图匹配与参数映射
  Step 3: 并行工具调用 (音频合成 + 参数解释)
  Step 4: 结果聚合

降级策略: LLM API 不可用时自动切换内置规则映射引擎
"""
import json
import logging
from typing import Optional
from langchain_openai import ChatOpenAI
from app.core.config import settings
from app.core.exceptions import LLMCallError, UnsupportedKeywordError
from app.agent.prompt import SYSTEM_PROMPT, PARSE_PROMPT_TEMPLATE
from app.agent.mapping import (
    extract_keywords,
    map_keywords_to_params,
    generate_explanation,
    generate_signal_flow,
    check_unsupported,
    is_vague_input,
    get_vague_guide,
)
from app.tools.audio_synthesizer import AudioSynthesizerTool
from app.tools.parameter_explainer import ParameterExplainerTool

logger = logging.getLogger(__name__)


class SynthAgent:
    """SynthWise 智能体编排器"""

    def __init__(self):
        self.tools = [
            AudioSynthesizerTool(),
            ParameterExplainerTool(),
        ]
        self._llm: Optional[ChatOpenAI] = None

    @property
    def llm(self) -> ChatOpenAI:
        """惰性初始化 LLM 客户端"""
        if self._llm is None:
            self._llm = ChatOpenAI(**settings.llm_kwargs)
        return self._llm

    async def generate(self, prompt_text: str, task_id: str) -> dict:
        """
        主入口: 执行完整的音色生成工作流

        Args:
            prompt_text: 用户音色描述
            task_id: 任务ID

        Returns:
            {
                "task_id": str,
                "audio_base64": str | None,
                "audio_meta": dict,
                "dsp_parameters": dict,
                "explanation": str,
                "signal_flow": str,
            }
        """
        logger.info(f"[{task_id}] 开始处理: {prompt_text}")

        # Step 0: 检查不支持的关键词
        unsupported = check_unsupported(prompt_text)
        if unsupported:
            word, suggestions = unsupported
            raise UnsupportedKeywordError(keyword=word, suggestions=suggestions)

        # Step 1: 语义解析 → 提取关键词 + 参数映射
        try:
            result = await self._llm_parse(prompt_text)
            keywords = result.get("keywords", [])
            dsp_params = result.get("dsp_parameters", {})
            explanation_llm = result.get("explanation", "")
            signal_flow = result.get("signal_flow", "")
            logger.info(f"[{task_id}] LLM 解析成功: keywords={keywords}")
        except Exception as e:
            logger.warning(f"[{task_id}] LLM 调用失败，降级至内置规则: {e}")
            result = self._fallback_parse(prompt_text)
            keywords = result.get("keywords", [])
            dsp_params = result.get("dsp_parameters", {})
            explanation_llm = ""
            signal_flow = ""

        # Step 2: 检查模糊输入
        if not keywords and is_vague_input(prompt_text):
            return {
                "task_id": task_id,
                "audio_base64": None,
                "audio_meta": settings.audio_meta,
                "dsp_parameters": {},
                "explanation": get_vague_guide(prompt_text),
                "signal_flow": "",
                "is_vague": True,
            }

        # Step 3: 并行调用工具 (音频合成 + 参数解释)
        # 使用内置规则确保参数完整性，LLM 结果优先
        final_params = dsp_params if dsp_params else map_keywords_to_params(keywords)

        # 音频合成
        audio_tool = AudioSynthesizerTool()
        audio_result = await audio_tool._arun(
            filter_params=final_params.get("filter", {}),
            adsr_params=final_params.get("adsr", {}),
            lfo_params=final_params.get("lfo", {}),
            effects=final_params.get("effects", []),
        )

        # 参数解释
        explainer_tool = ParameterExplainerTool()
        explainer_result = await explainer_tool._arun(
            dsp_parameters=final_params,
            user_keywords=keywords,
        )

        # Step 4: 结果聚合
        combined_explanation = explanation_llm or explainer_result.get("explanation", "")
        combined_signal_flow = signal_flow or explainer_result.get("signal_flow", "")
        combined_params = explainer_result.get("dsp_parameters", final_params)

        return {
            "task_id": task_id,
            "audio_base64": audio_result.get("audio_base64"),
            "audio_meta": audio_result.get("audio_meta", settings.audio_meta),
            "dsp_parameters": combined_params,
            "explanation": combined_explanation,
            "signal_flow": combined_signal_flow,
            "is_vague": False,
        }

    async def _llm_parse(self, prompt_text: str) -> dict:
        """
        Step 1+2: 使用 LLM 解析描述并映射参数
        """
        prompt = PARSE_PROMPT_TEMPLATE.format(user_input=prompt_text)

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]

        response = await self.llm.ainvoke(messages)
        content = response.content.strip()

        # 清理 LLM 输出中可能的 markdown 代码块标记
        if content.startswith("```"):
            lines = content.split("\n")
            # 移除首行的 ```json 或 ```
            if lines[0].startswith("```"):
                lines = lines[1:]
            # 移除末行的 ```
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            content = "\n".join(lines)

        try:
            result = json.loads(content)
        except json.JSONDecodeError:
            # 尝试从内容中提取 JSON 块
            import re
            match = re.search(r"\{.*\}", content, re.DOTALL)
            if match:
                result = json.loads(match.group())
            else:
                raise LLMCallError(f"LLM 返回格式无法解析: {content[:200]}")

        return {
            "keywords": result.get("keywords", []),
            "dsp_parameters": result.get("dsp_parameters", {}),
            "explanation": result.get("explanation", ""),
            "signal_flow": result.get("signal_flow", ""),
        }

    def _fallback_parse(self, prompt_text: str) -> dict:
        """
        降级策略: 使用内置规则映射引擎
        不同输入即使无关键词匹配，也会通过 prompt hash 产生不同参数
        """
        import hashlib

        keywords = extract_keywords(prompt_text)
        dsp_params = map_keywords_to_params(keywords)

        # 如果没有匹配到任何关键词，根据 prompt 文本哈希微调默认参数
        if not keywords:
            prompt_hash = hashlib.md5(prompt_text.encode()).digest()
            seed_val = int.from_bytes(prompt_hash[:4], 'big') / 0xFFFFFFFF

            # 根据种子在合理范围内微调参数
            dsp_params["filter"]["cutoff_freq"] = int(1500 + seed_val * 5000)
            dsp_params["filter"]["resonance"] = round(0.1 + seed_val * 0.6, 2)
            dsp_params["adsr"]["attack"] = int(3 + seed_val * 40)
            dsp_params["adsr"]["decay"] = int(100 + seed_val * 600)
            dsp_params["adsr"]["sustain"] = round(-12 + seed_val * 10, 1)
            dsp_params["adsr"]["release"] = int(200 + seed_val * 1500)

            # 根据文本特征选择滤波器类型
            text_lower = prompt_text.lower()
            if any(w in text_lower for w in ['bright', 'metal', 'sharp']):
                dsp_params["filter"]["type"] = "HPF"
            elif any(w in text_lower for w in ['dark', 'ambient', 'soft', 'warm']):
                dsp_params["filter"]["type"] = "LPF"
            elif any(w in text_lower for w in ['ring', 'bell']):
                dsp_params["filter"]["type"] = "BPF"

        return {
            "keywords": keywords,
            "dsp_parameters": dsp_params,
            "explanation": "",
            "signal_flow": "",
        }


# 全局单例
synth_agent = SynthAgent()