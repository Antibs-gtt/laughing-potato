"""
SynthWise 全局异常处理
定义所有业务异常类和错误码
"""
from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError


# ========== 错误码定义 ==========
class ErrorCode:
    """统一错误码"""
    INPUT_EMPTY_OR_SHORT = 40001       # 输入内容为空/过短
    UNSUPPORTED_KEYWORD = 40002        # 包含不支持音色词汇
    LLM_CALL_FAILED = 50001            # LLM 调用失败
    AUDIO_SYNTH_FAILED = 50002         # 音频合成 DSP 异常
    AGENT_TIMEOUT = 50401              # Agent 执行超时
    CONCURRENCY_LIMIT = 42901          # 并发超限
    INTERNAL_ERROR = 50000             # 内部未知错误


# ========== 业务异常类 ==========
class SynthWiseException(Exception):
    """基础业务异常"""
    def __init__(self, code: int, msg: str, error_detail: str = ""):
        self.code = code
        self.msg = msg
        self.error_detail = error_detail


class InputValidationError(SynthWiseException):
    """输入校验异常"""
    def __init__(self, msg: str, code: int = ErrorCode.INPUT_EMPTY_OR_SHORT):
        super().__init__(code=code, msg=msg)


class UnsupportedKeywordError(SynthWiseException):
    """不支持的关键词"""
    def __init__(self, keyword: str, suggestions: list):
        self.keyword = keyword
        self.suggestions = suggestions
        msg = f"当前版本暂不支持'{keyword}'，建议使用：{'、'.join(suggestions)}"
        super().__init__(code=ErrorCode.UNSUPPORTED_KEYWORD, msg=msg)


class LLMCallError(SynthWiseException):
    """LLM 调用异常"""
    def __init__(self, detail: str = ""):
        super().__init__(
            code=ErrorCode.LLM_CALL_FAILED,
            msg="大模型服务暂时不可用，使用备用规则引擎生成（功能可能受限）",
            error_detail=detail,
        )


class AudioSynthError(SynthWiseException):
    """音频合成异常"""
    def __init__(self, detail: str = ""):
        super().__init__(
            code=ErrorCode.AUDIO_SYNTH_FAILED,
            msg="音频合成失败，请稍后重试",
            error_detail=detail,
        )


class AgentTimeoutError(SynthWiseException):
    """Agent 超时"""
    def __init__(self):
        super().__init__(
            code=ErrorCode.AGENT_TIMEOUT,
            msg="生成时间较长，请稍后重试",
        )


# ========== FastAPI 全局异常处理器 ==========
async def synthwise_exception_handler(request: Request, exc: SynthWiseException) -> JSONResponse:
    """统一业务异常处理"""
    return JSONResponse(
        status_code=400 if exc.code < 50000 else 500,
        content={
            "code": exc.code,
            "msg": exc.msg,
            "error_detail": exc.error_detail if exc.error_detail else "",
            "task_id": "",
        },
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Pydantic 校验异常处理"""
    return JSONResponse(
        status_code=400,
        content={
            "code": ErrorCode.INPUT_EMPTY_OR_SHORT,
            "msg": "请求参数格式有误，请检查输入",
            "error_detail": str(exc.errors()) if hasattr(exc, 'errors') else str(exc),
            "task_id": "",
        },
    )


async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """未捕获的通用异常处理"""
    return JSONResponse(
        status_code=500,
        content={
            "code": ErrorCode.INTERNAL_ERROR,
            "msg": "服务内部错误，请稍后重试",
            "error_detail": str(exc),
            "task_id": "",
        },
    )