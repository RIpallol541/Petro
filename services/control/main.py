from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import docker

app = FastAPI(title="Control API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_client = docker.from_env()
ALLOWED = {"users", "orders", "payments", "analytics"}


def _get(service: str):
    if service not in ALLOWED:
        raise HTTPException(status_code=400, detail="Not allowed")
    try:
        return _client.containers.get(f"petro-{service}-1")
    except docker.errors.NotFound:
        raise HTTPException(status_code=404, detail="Container not found")


@app.post("/control/{service}/stop")
def stop_service(service: str):
    c = _get(service)
    c.stop(timeout=5)
    return {"service": service, "action": "stopped"}


@app.post("/control/{service}/start")
def start_service(service: str):
    c = _get(service)
    c.start()
    return {"service": service, "action": "started"}


@app.get("/control/{service}/status")
def service_status(service: str):
    c = _get(service)
    c.reload()
    return {"service": service, "status": c.status}


@app.get("/health")
def health():
    return {"status": "ok"}
