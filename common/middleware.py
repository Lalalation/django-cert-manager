"""请求耗时中间件：记录每个请求的耗时，异常请求同样记录。"""
import logging
import time

logger = logging.getLogger("request.timing")

# 静态资源与健康检查不计入，避免污染耗时统计
SKIP_PREFIXES = ("/static/", "/favicon.ico", "/api/health/")


class RequestTimingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        started = time.perf_counter()
        status = 500
        response = None
        try:
            response = self.get_response(request)
            status = response.status_code
            return response
        finally:
            # finally 保证视图抛异常时也能记录到耗时
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            if not request.path.startswith(SKIP_PREFIXES):
                logger.info(
                    "method=%s path=%s status=%s duration_ms=%s",
                    request.method,
                    request.get_full_path(),
                    status,
                    elapsed_ms,
                )
            if response is not None:
                response["X-Request-Duration-Ms"] = str(elapsed_ms)
