from fastapi import FastAPI, Request, Response
from fastapi.exceptions import HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from src.constants import Constants
from starlette.middleware.gzip import GZipMiddleware
from src.services.redis.redis_client import RedisService
from src.services.monitor import monitor_client
from src.services.monitor import shared_monitor
from src.services.db import database
from src.services.limiter import limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from src.routes import monitor
from src.constants import Constants
import time
import uvicorn
import contextlib
import asyncio


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    print(f"[API] [STARTING {Constants.API_NAME}]")    
    
    # [Redis]
    await RedisService.check_connection()
    
    # [PostgreSql INIT]
    await database.connect()
    
    # [System Monitor]    
    
    monitor_task = asyncio.create_task(monitor_client.periodic_update())
    shared_monitor_task = asyncio.create_task(shared_monitor.publish_metrics())

    print(f"[API] [{Constants.API_NAME} STARTED]")

    yield
        
    # [SystemMonitor]
    monitor_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await monitor_task
        
    shared_monitor_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await shared_monitor_task
        
    # [Redis]
    await RedisService.close()
    
    # [PostgreSql CLOSE]
    await database.disconnect()

    print(f"[API] [SHUTTING DOWN {Constants.API_NAME}]")


app = FastAPI(
    title=Constants.API_NAME, 
    description=Constants.API_DESCR,
    version=Constants.API_VERSION,
    lifespan=lifespan,
    docs_url="/docs" if not Constants.IS_PRODUCTION else None,
    redoc_url="/redoc" if not Constants.IS_PRODUCTION else None,
)

app.mount("/static", StaticFiles(directory="static"), name="static")


############################ ROUTES #############################

@app.get("/")
def read_root():
    return {"status": "ok"}


@app.get("/favicon.ico")
async def favicon():
    return FileResponse("static/favicon/favicon.ico")

@app.get("/ping")
@limiter.limit("60/minute")
async def ping(request: Request):
    return {
        "ping": "pong", 
        "timestamp": time.time()
    }


app.include_router(monitor.router)


########################## MIDDLEWARES ##########################

app.state.limiter = limiter
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(SlowAPIMiddleware)

@app.middleware("http")
async def security_middleware(request: Request, call_next):
    start_time = time.perf_counter()
    
    # 1. Body size check (otimizado)
    content_length = request.headers.get("content-length")
    if content_length:
        if int(content_length) > Constants.MAX_BODY_SIZE:
            raise HTTPException(
                status_code=413,
                detail=f"Request too large. Max: {Constants.MAX_BODY_SIZE} bytes"
            )
    else:
        # Streaming check (otimizado)
        chunks = []
        total_size = 0
        async for chunk in request.stream():
            chunks.append(chunk)
            total_size += len(chunk)
            if total_size > Constants.MAX_BODY_SIZE:
                raise HTTPException(
                    status_code=413,
                    detail=f"Request too large. Max: {Constants.MAX_BODY_SIZE} bytes"
                )
        request._body = b"".join(chunks)
    
    # 2. Process request
    response: Response = await call_next(request)
    
    # 3. Security headers (sempre aplicar)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    
    # 4. HSTS (apenas em produção com HTTPS)
    if request.url.scheme == "https":
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains"
        )
    
    # 5. Frame protection (ajustar conforme necessidade)    
    response.headers["X-Frame-Options"] = "DENY"
    
    # 6. Permissions Policy (ajustar para PDV)
    response.headers["Permissions-Policy"] = (
        "camera=(self), "        # Permitir câmera para scanner
        "geolocation=(self), "   # Permitir localização se necessário
        "microphone=(), "
        "payment=(self), "
        "usb=(), "
        "interest-cohort=()"
    )
        
    if any(request.url.path.startswith(path) for path in Constants.DOCS_PATHS):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' cdn.jsdelivr.net unpkg.com; "
            "style-src 'self' 'unsafe-inline' cdn.jsdelivr.net fonts.googleapis.com; "
            "img-src 'self' data: https:; "
            "font-src 'self' data: fonts.gstatic.com; "
            "connect-src 'self'; "
            "frame-ancestors 'none';"
        )
    elif response.headers.get("content-type", "").startswith("text/html"):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self' data:; "
            "connect-src 'self'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self';"
        )
    else:
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; "
            "frame-ancestors 'none';"
        )
        
    response_time_ms = (time.perf_counter() - start_time) * 1000
    monitor_client.SystemMonitor().increment_request(response_time_ms)
    
    if response.status_code >= 400:
        monitor_client.SystemMonitor().increment_error()
    
    return response


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={
            "error": "rate_limit_exceeded",
            "detail": f"Limite atingido: {exc.detail}",
            "retry_after": request.headers.get("Retry-After"),
        },
        headers={"Retry-After": request.headers.get("Retry-After", "60")},
    )


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=Constants.FASTAPI_HOST,
        port=Constants.FASTAPI_PORT,
        workers=Constants.NUM_WORKERS,
        loop="uvloop",
        http="httptools",
        # log_level="warning",
        limit_concurrency=1000,
        timeout_keep_alive=5
    )