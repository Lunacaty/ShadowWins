from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import GROUPS, GROUP_LABELS, LEADERS, MPS, STREAK_OPTIONS
from app.database import get_setting, init_db, set_setting
from app.models import SettingsUpdate
from app.routers import analytics, cards, recognition, rules, scraper, svwb


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # 干净初始化数据库，绝不自动写入任何演示/假数据，保证打包后的 Electron 应用始终使用真实数据
    init_db()
    yield


app = FastAPI(
    title="ShadowWins Studio API",
    version="2.1.0",
    description="Shadowverse: Worlds Beyond 连胜采集、svwbmeta / sva 卡图与 Tier/CR 同步、OpenCV 识别与环境分析统一后端",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(cards.router)
app.include_router(rules.router)
app.include_router(scraper.router)
app.include_router(recognition.router)
app.include_router(analytics.router)
app.include_router(svwb.router)


@app.get("/api/health")
def health():
    return {"ok": True, "service": "ShadowWins Studio Backend", "version": "2.1.0"}


@app.get("/api/meta")
def meta():
    return {
        "leaders": LEADERS,
        "mps": MPS,
        "groups": GROUPS,
        "group_labels": GROUP_LABELS,
        "streak_options": STREAK_OPTIONS,
        "settings": {
            "proxy": get_setting("proxy", ""),
            "svwbmeta_url": get_setting("svwbmeta_url", "https://svwbmeta.com/cards"),
            "default_season_id": get_setting("default_season_id", "67"),
            "recognition_threshold": get_setting("recognition_threshold", 0.75),
        },
    }


@app.put("/api/settings")
def update_settings(req: SettingsUpdate):
    if req.proxy is not None:
        set_setting("proxy", req.proxy.strip())
    if req.svwbmeta_url is not None:
        set_setting("svwbmeta_url", req.svwbmeta_url.strip())
    if req.default_season_id is not None:
        set_setting("default_season_id", req.default_season_id.strip())
    if req.recognition_threshold is not None:
        set_setting("recognition_threshold", float(req.recognition_threshold))
    return {"ok": True}
