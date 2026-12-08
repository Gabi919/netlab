import asyncio
import logging
import re
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import APIRouter, FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .modules.diagnostics import PingRequest, TracerouteRequest, run_probe
from .modules.monitoring import Monitoring
from .modules.virtualization import ApiError, Lab

LOCAL_HOST = re.compile(r"(?:localhost|127\.0\.0\.1)(?::[0-9]{1,5})?", re.IGNORECASE)
LOCAL_ORIGINS = {
    f"http://{host}:{port}"
    for host in ("localhost", "127.0.0.1")
    for port in (5173, 8000)
}
logger = logging.getLogger(__name__)


def error_response(error: ApiError) -> JSONResponse:
    return JSONResponse(
        status_code=error.status,
        content={"error": {"code": error.code, "message": str(error), "device_id": error.device_id}},
    )


def create_app(lab: Lab | None = None) -> FastAPI:
    lab = lab if lab is not None else Lab()
    monitoring = Monitoring(lab)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        try:
            await run_in_threadpool(lab.health)
        except ApiError as exc:
            logger.warning("NetLab: %s", exc)
        stopped = asyncio.Event()
        collector = asyncio.create_task(monitoring.run(stopped))
        try:
            yield
        finally:
            stopped.set()
            await collector

    app = FastAPI(title="NetLab", version="0.5.0", lifespan=lifespan)
    routes = APIRouter(prefix="/api/v1")

    @app.middleware("http")
    async def check_local_request(request: Request, call_next):
        hosts = request.headers.getlist("host")
        if len(hosts) != 1 or LOCAL_HOST.fullmatch(hosts[0]) is None:
            return error_response(ApiError(400, "INVALID_HOST", "API-ul NetLab acceptă doar adrese locale."))
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            origins = request.headers.getlist("origin")
            if origins and (len(origins) != 1 or origins[0] not in LOCAL_ORIGINS):
                return error_response(ApiError(403, "INVALID_ORIGIN", "Originea browserului nu este autorizată."))
        return await call_next(request)

    @app.exception_handler(ApiError)
    async def api_error_handler(_: Request, error: ApiError):
        return error_response(error)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_: Request, error: RequestValidationError):
        details = []
        for problem in error.errors()[:3]:
            location = ".".join(str(item) for item in problem["loc"])
            details.append(f"{location}: {problem['msg']}")
        return error_response(ApiError(422, "INVALID_REQUEST", "Cerere invalidă. " + " ".join(details)))

    @routes.get("/health")
    def health():
        return lab.health()

    @routes.get("/topology")
    def topology():
        return lab.topology().model_dump(mode="json", exclude_none=True)

    @routes.get("/devices")
    def devices():
        return monitoring.update_devices(lab.devices())

    @routes.get("/monitoring")
    def metrics():
        return monitoring.metrics()

    @routes.get("/alerts")
    def alerts():
        return monitoring.alerts()

    @routes.get("/devices/{device_id}/config")
    def device_config(device_id: str):
        return lab.device_configuration(device_id)

    @routes.post("/lab/{action}")
    def lab_action(action: Literal["start", "stop", "reset"]):
        return lab.change_lab(action)

    @routes.post("/devices/{device_id}/{action}")
    def device_action(device_id: str, action: Literal["start", "stop"]):
        return lab.change_device(device_id, action)

    @routes.post("/diagnostics/ping")
    def ping(probe: PingRequest):
        return run_probe(lab, probe)

    @routes.post("/diagnostics/traceroute")
    def traceroute(probe: TracerouteRequest):
        return run_probe(lab, probe)

    app.include_router(routes)
    return app


app = create_app()
