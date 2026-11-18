import time
import logging
from dotenv import load_dotenv

# QUAN TRỌNG: load_dotenv() phải gọi TRƯỚC mọi import project để các module
# đọc được biến môi trường tại thời điểm import.
load_dotenv()

from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from app.config import settings
from app.models.core import BaseResponse, HealthResponse
from app.routes import security
from app.routes import content
from app.routes import rag

logging.basicConfig(
    level=logging.INFO if not settings.debug else logging.DEBUG,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("SmartWebAI")


app = FastAPI(
    title=settings.app_title,
    description=settings.app_description,
    version=settings.app_version,
)

# Module 2/3: cho phép extension gọi backend local từ Chrome.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[],
    allow_origin_regex=r"^chrome-extension://[a-p]{32}$|^http://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Module vận hành: ghi log method, path, status và thời gian xử lý."""
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    logger.info(f"{request.method} {request.url.path} - Status: {response.status_code} - Time: {process_time:.4f}s")
    return response

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Module vận hành: chuyển lỗi không dự kiến thành response JSON thống nhất."""
    logger.error(f"Lỗi hệ thống: {str(exc)}")
    return JSONResponse(
        status_code=500,
        content={"success": False, "error": "Internal Server Error", "details": str(exc) if settings.debug else None}
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Module 2/3: trả lỗi 422 dễ đọc khi yêu cầu không đúng schema."""
    return JSONResponse(
        status_code=422,
        content={"success": False, "error": "Validation Error", "details": exc.errors()}
    )

app.include_router(security.router)
app.include_router(content.router)
app.include_router(rag.router)  # FR4.1 / FR4.2 / FR4.3

_TEST_PAGES_DIR = Path(__file__).resolve().parents[2] / "test_pages"
if _TEST_PAGES_DIR.is_dir():
    app.mount("/test-pages", StaticFiles(directory=str(_TEST_PAGES_DIR), html=True), name="test-pages")

@app.get("/", response_model=BaseResponse)
async def health_check():
    return {"success": True, "data": {"status": "ok"}}

@app.get("/api/health", response_model=HealthResponse)
async def api_health():
    return {
        "status": "healthy",
        "service": settings.service_name,
        "version": settings.app_version,
        "environment": "development" if settings.debug else "production"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug
    )
