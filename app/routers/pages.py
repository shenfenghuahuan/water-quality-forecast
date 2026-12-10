"""
页面路由
提供 Jinja2 模板渲染
"""
from fastapi import APIRouter, Request, Depends
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.db import crud

router = APIRouter(tags=["Pages"])

templates = Jinja2Templates(directory="app/templates")


@router.get("/")
async def index(request: Request, db: Session = Depends(get_db)):
    """首页 - 历史数据分析驾驶舱"""
    provinces = crud.get_all_provinces(db)
    min_time, max_time = crud.get_time_range(db)
    
    return templates.TemplateResponse("index.html", {
        "request": request,
        "page_title": "水质监测分析驾驶舱",
        "provinces": provinces,
        "min_date": min_time.strftime("%Y-%m-%d") if min_time else "2021-01-01",
        "max_date": max_time.strftime("%Y-%m-%d") if max_time else "2025-12-31"
    })


@router.get("/diagnosis")
async def diagnosis(request: Request):
    """智能水质诊断页面"""
    return templates.TemplateResponse("diagnosis.html", {
        "request": request,
        "page_title": "智能水质诊断"
    })


@router.get("/forecast")
async def forecast(request: Request, db: Session = Depends(get_db)):
    """未来趋势预警页面"""
    provinces = crud.get_all_provinces(db)
    river_basins = crud.get_all_river_basins(db)
    min_time, max_time = crud.get_time_range(db)
    
    return templates.TemplateResponse("forecast.html", {
        "request": request,
        "page_title": "水质趋势预警",
        "provinces": provinces,
        "river_basins": river_basins,
        "min_date": min_time.strftime("%Y-%m-%d") if min_time else "2021-01-01",
        "max_date": max_time.strftime("%Y-%m-%d") if max_time else "2025-12-31"
    })
