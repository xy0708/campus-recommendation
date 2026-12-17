"""补充稳定性、消融和实际TCP接口测试。"""
import os,sys,json,time,subprocess,urllib.request,importlib.util
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'.deps'),str(ROOT)]
import numpy as np
from scripts.experiments import split_rows,leave_out,rec_metric,score,dump
from ml import data as D,supervised as SV,recommend as RC
from ml.social_improved import SocialImproved

def stability():
    d=D.load_all(ROOT/'data');results=[]
    for seed in [7,19,42]:
        tr,va,te=split_rows(d['texts'],seed)
        X,y,v,l=D.build_text_matrix(tr+va);T,ty,_,_=D.build_text_matrix(te,v,l)
        m=SV.LogisticRegression(lr=.1,l2=.1,epochs=200).fit(X,y)
        results.append({'seed':seed,**score(ty,m.predict(T))})
    dump('stability_classification',{'protocol':'固定先前选定的参数，变化分层切分随机种子；不再选参数','results':results})
    R=D.build_matrix(d['inter'],len(d['users']),len(d['items']))
    W=np.zeros((len(R),len(R)))
    for a,b,w in D.social_edges(d['social'],len(R)):W[a,b]=W[b,a]=w
    rows=[]
    for seed in [7,19,42]:
        tr,te=leave_out(R,seed=seed)
        for name,m,graph in [('itemknn',RC.ItemKNN(),None),('mf_no_social',RC.MF(epochs=40,seed=seed),None),
                              ('social_fixed',RC.SocialMF(epochs=40,seed=seed,alpha=.6),W),
                              ('social_no_edges',RC.SocialMF(epochs=40,seed=seed,alpha=.6),np.zeros_like(W)),
                              ('combined',SocialImproved(epochs=40,seed=seed,alpha=.6),W)]:
            t=time.perf_counter()
            m.fit(tr) if graph is None else m.fit(tr,graph)
            rows.append({'seed':seed,'model':name,**rec_metric(tr,te,m.score(tr)),'elapsed_sec':time.perf_counter()-t})
            dump('stability_recommendation',{'protocol':'three outer split/model seeds; alpha fixed at 0.6 from prior inner validation','results':rows})

def request(port,path,data=None):
    payload=json.dumps(data).encode() if data is not None else None
    req=urllib.request.Request(f'http://127.0.0.1:{port}'+path,data=payload,headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=15) as r:return json.load(r)

def http_benchmark():
    rows=[]
    for mode,port in [('baseline',8121),('optimized',8122)]:
        env={**os.environ,'PYTHONPATH':str(ROOT/'.deps'),'CAMPUS_SERVING_MODE':mode,'LLM_BACKEND':'mock'}
        with open(ROOT/'runtime'/f'http_{mode}.log','w',encoding='utf-8') as log:
            proc=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port),'--no-access-log'],cwd=ROOT,env=env,stdout=log,stderr=log)
            try:
                for _ in range(100):
                    try:request(port,'/api/stats');break
                    except Exception:time.sleep(.1)
                for i in range(1,101):request(port,f'/api/recommend?user_id=u{i:04d}')
                samples=[]
                for i in range(200):
                    t=time.perf_counter();request(port,f'/api/recommend?user_id=u{i%100+1:04d}');samples.append((time.perf_counter()-t)*1000)
                stat=request(port,'/api/stats')
                batch=[];single=[];uids=[f'u{i:04d}' for i in range(1,21)]
                for _ in range(20):
                    t=time.perf_counter()
                    for uid in uids:request(port,f'/api/recommend?user_id={uid}')
                    single.append((time.perf_counter()-t)*1000)
                    t=time.perf_counter();request(port,'/api/recommend/batch',{'user_ids':uids});batch.append((time.perf_counter()-t)*1000)
                rows.append({'mode':mode,'requests':200,'p50_ms':float(np.percentile(samples,50)),'p95_ms':float(np.percentile(samples,95)),
                             'raw_ms':samples,'phase_p95_ms':stat['p95_ms'],
                             '20_users_single_p95_ms':float(np.percentile(single,95)),
                             '20_users_batch_p95_ms':float(np.percentile(batch,95))})
            finally:proc.terminate();proc.wait(timeout=15)
    dump('http_performance',{'protocol':'Actual localhost TCP/HTTP requests via urllib; sequential client; 100 warmups then 200 measured; optimized cache warm; no LLM in recommendation path; each phase percentile reported separately','results':rows})

if __name__=='__main__':
    (ROOT/'runtime').mkdir(exist_ok=True)
    if '--http-only' not in sys.argv:stability()
    http_benchmark()
    print('finished')
