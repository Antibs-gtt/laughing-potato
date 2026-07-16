"""
SynthWise FastAPI 路由定义
"""
import time
import logging
from fastapi import APIRouter, Request
from app.schemas.models import (
    GenerateRequest,
    GenerateResponse,
    GenerateData,
    ErrorResponse,
    HealthResponse,
)
from app.agent.synth_agent import synth_agent
from app.core.exceptions import (
    SynthWiseException,
    InputValidationError,
    UnsupportedKeywordError,
    ErrorCode,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1")


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """服务健康检测"""
    return HealthResponse()


@router.post("/synth/generate", response_model=GenerateResponse)
async def generate_sound(request: Request, body: GenerateRequest):
    """
    音色生成主接口

    触发 Agent 完整工作流：
    语义解析 → 参数映射 → 音频合成 + 参数解释 → 结果聚合
    """
    task_id = body.task_id
    prompt_text = body.prompt_text.strip()
    start_time = time.time()

    logger.info(f"[{task_id}] 收到生成请求: prompt='{prompt_text}'")

    # Step 0: 前端已做了基本校验，后端做二次校验
    if not prompt_text:
        raise InputValidationError(
            msg="请描述您想要的音色，例如：温暖、厚实的低音",
            code=ErrorCode.INPUT_EMPTY_OR_SHORT,
        )
    if len(prompt_text) < 2:
        raise InputValidationError(
            msg="请提供更详细的音色描述，2-200字为宜",
            code=ErrorCode.INPUT_EMPTY_OR_SHORT,
        )

    # 截断至 200 字符
    if len(prompt_text) > 200:
        prompt_text = prompt_text[:200]
        logger.info(f"[{task_id}] 输入超过200字符，已截断")

    try:
        result = await synth_agent.generate(prompt_text, task_id)
    except SynthWiseException:
        raise
    except Exception as e:
        logger.error(f"[{task_id}] 未知错误: {e}", exc_info=True)
        raise SynthWiseException(
            code=ErrorCode.INTERNAL_ERROR,
            msg="服务内部错误，请稍后重试",
            error_detail=str(e),
        )

    elapsed = time.time() - start_time
    logger.info(f"[{task_id}] 生成完成，耗时 {elapsed:.2f}s")

    return GenerateResponse(
        code=200,
        msg="success",
        data=GenerateData(
            task_id=task_id,
            audio_base64=result.get("audio_base64"),
            dsp_parameters=result.get("dsp_parameters", {}),
            explanation=result.get("explanation", ""),
            signal_flow=result.get("signal_flow", ""),
        ),
    )