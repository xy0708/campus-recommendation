"""校园社群应用；演示数据用户编号登录，不作为生产身份认证。"""
import sys,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from fastapi import FastAPI,HTTPException,Query
from fastapi.responses import HTMLResponse
from app.service import CampusService
app=FastAPI(title="校园社群推荐与审核平台")
service=CampusService(ROOT)

def invoke(fn,*args,**kwargs):
    try:return fn(*args,**kwargs)
    except ValueError as exc:raise HTTPException(400,str(exc))

@app.get("/",response_class=HTMLResponse)
def index():return (ROOT/"app/static/index.html").read_text(encoding="utf-8")

@app.post("/api/login")
def login(body:dict):
    uid=body.get("user_id","")
    if not isinstance(uid,str) or not uid:
        raise HTTPException(400,"user_id must be a non-empty string")
    if uid not in service.users:raise HTTPException(404,"用户不存在")
    return {"user_id":uid,"name":"用户"+uid[1:]}

@app.get("/api/recommend")
def recommend(user_id:str,k:int=Query(10,ge=1,le=50)):
    return invoke(service.recommend,user_id,k,optimized=os.getenv('CAMPUS_SERVING_MODE','optimized')!='baseline')

@app.post("/api/recommend/batch")
def batch(body:dict):return invoke(service.batch,body.get("user_ids"),body.get("k",10))

@app.post("/api/publish")
def publish(body:dict):
    return invoke(service.publish,body.get("user_id",""),body.get("text",""),body.get("category","课程资料"))

@app.get("/api/audit")
def audit(limit:int=Query(20,ge=1,le=200)):return service.audits(limit)

@app.get("/api/stats")
def stats():return service.stats()

if __name__=="__main__":
    import uvicorn
    uvicorn.run(app,host="127.0.0.1",port=8000)
