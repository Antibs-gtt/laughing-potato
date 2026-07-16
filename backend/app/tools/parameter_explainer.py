"""
参数解释工具 (LangChain BaseTool)
将 DSP 参数转换为人类可读的说明文字
"""
from langchain.tools import BaseTool
from app.agent.mapping import generate_explanation, generate_signal_flow


class ParameterExplainerTool(BaseTool):
    """Parameter Explainer Tool - DSP 参数 → 人类可读说明"""

    name: str = "parameter_explainer"
    description: str = (
        "将映射后的 DSP 参数值转为人类可读的结构化 JSON 和自然语言解释，"
        "帮助用户理解'为什么是这个声音'。"
        "输入参数: dsp_parameters (标准 DSP 参数 JSON) 和 user_keywords (音色关键词列表)。"
        "返回标准化的参数、自然语言解释和信号流文本。"
        "调用时机: 每次音色生成请求必须调用。"
    )

    def _run(
        self,
        dsp_parameters: dict = None,
        user_keywords: list = None,
    ) -> dict:
        """同步执行"""
        return self._execute(dsp_parameters, user_keywords)

    async def _arun(
        self,
        dsp_parameters: dict = None,
        user_keywords: list = None,
    ) -> dict:
        """异步执行（优先使用）"""
        return self._execute(dsp_parameters, user_keywords)

    def _execute(
        self,
        dsp_parameters: dict = None,
        user_keywords: list = None,
    ) -> dict:
        """统一执行逻辑"""
        dsp_parameters = dsp_parameters or {}
        user_keywords = user_keywords or []

        explanation = generate_explanation(user_keywords, dsp_parameters)
        signal_flow = generate_signal_flow(dsp_parameters)

        # 标准化参数结构
        params = {
            "filter": dsp_parameters.get("filter", {}),
            "adsr": dsp_parameters.get("adsr", {}),
            "lfo": dsp_parameters.get("lfo", {}),
            "effects": dsp_parameters.get("effects", []),
        }

        return {
            "dsp_parameters": params,
            "explanation": explanation,
            "signal_flow": signal_flow,
        }