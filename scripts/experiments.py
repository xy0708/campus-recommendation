"""python scripts/experiments.py; each reported number has raw machine-readable output."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'.deps'),str(ROOT)]
import argparse,csv,hashlib,importlib.util,json,time,platform
import numpy as np
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from ml import data as D, supervised as SV, cluster as CL, recommend as RC
from ml.social_improved import SocialImproved
from ml.llm_client import LLMClient
from app.service import CampusService

OUT=ROOT/'reports/experiments'
OUT.mkdir(parents=True,exist_ok=True)

def dump(name,value):
    (OUT/(name+'.json')).write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')

def score(y,p):
    labels=sorted(set(y)|set(p))
    f=[]
    for c in labels:
        tp=int(((y==c)&(p==c)).sum());fp=int(((y!=c)&(p==c)).sum());fn=int(((y==c)&(p!=c)).sum())
        f.append(2*tp/(2*tp+fp+fn) if tp else 0)
    return {'accuracy':float((y==p).mean()),'macro_f1':float(np.mean(f))}

def split_rows(rows,seed=7):
    rng=np.random.default_rng(seed);train=[];val=[];test=[]
    for label in sorted({r['label'] for r in rows}):
        group=[r for r in rows if r['label']==label]
        idx=rng.permutation(len(group));a=int(len(group)*.6);b=int(len(group)*.8)
        train.extend(group[i] for i in idx[:a]);val.extend(group[i] for i in idx[a:b]);test.extend(group[i] for i in idx[b:])
    return train,val,test

def supervised(d):
    tr,va,te=split_rows(d['texts'])
    X,y,vocab,labels=D.build_text_matrix(tr)
    V,vy,_,_=D.build_text_matrix(va,vocab,labels)
    results=[]
    for lr in [.1,.3,.5]:
        for l2 in [0,.001,.01,.1]:
            for epochs in [200,400]:
                t=time.perf_counter();m=SV.LogisticRegression(lr,epochs,l2).fit(X,y)
                row={'lr':lr,'l2':l2,'epochs':epochs,**score(vy,m.predict(V)),
                     'elapsed_sec':time.perf_counter()-t,'loss':m.loss_history_}
                results.append(row);dump('logreg_search',results)
    best=max(r['macro_f1'] for r in results)
    candidates=[r for r in results if r['macro_f1']>=best-.005]
    chosen=min(candidates,key=lambda r:(r['epochs'],-r['l2'],-r['macro_f1']))
    FX,Fy,fv,fl=D.build_text_matrix(tr+va)
    TX,Ty,_,_=D.build_text_matrix(te,fv,fl)
    final=SV.LogisticRegression(**{k:chosen[k] for k in ['lr','l2','epochs']}).fit(FX,Fy)
    comparisons={'logreg':score(Ty,final.predict(TX))}
    for name,model in [('knn',SV.KNN(3)),('nb',SV.GaussianNB()),('tree',SV.DecisionTree(6))]:
        model.fit(FX,Fy);comparisons[name]=score(Ty,model.predict(TX))
    dump('supervised_final',{'seed':7,'split':'stratified 60/20/20; train-only vocabulary; final refit train+validation',
         'counts':[len(tr),len(va),len(te)],'selected':{k:v for k,v in chosen.items() if k!='loss'},
         'selection_rule':'within 0.005 validation Macro-F1 of best, prefer fewer epochs then stronger regularization',
         'validation_best_f1':best,'test':comparisons,'test_ids':[r['text_id'] for r in te]})
    fig,ax=plt.subplots(figsize=(8,4))
    for r in results:
        if r['lr']==chosen['lr'] and r['epochs']==400:
            ax.plot(r['loss'],label=f"L2={r['l2']}")
    ax.set(xlabel='Epoch',ylabel='Training objective',title='Logistic regression convergence');ax.legend();fig.tight_layout();fig.savefig(OUT/'logreg_convergence.png',dpi=180);plt.close(fig)

def clustering(d):
    R=D.build_matrix(d['inter'],len(d['users']),len(d['items']))
    X=R/(np.linalg.norm(R,axis=1,keepdims=True)+1e-9);rows=[]
    for k in [2,3,4,5,6,8]:
        for seed in [7,19,42]:
            history=[];t=time.perf_counter();lab,C,inertia=CL.kmeans(X,k,seed,history=history)
            rows.append({'k':k,'seed':seed,'silhouette':CL.silhouette(X,lab),'inertia':float(inertia),
                         'iterations':len(history),'inertia_history':history,'elapsed_sec':time.perf_counter()-t})
            dump('kmeans_search',rows)
    summary=[{'k':k,'mean':float(np.mean([r['silhouette'] for r in rows if r['k']==k])),
              'std':float(np.std([r['silhouette'] for r in rows if r['k']==k]))} for k in [2,3,4,5,6,8]]
    for r in summary:r['robust_score']=r['mean']-.5*r['std']
    chosen=max(summary,key=lambda r:r['robust_score'])
    dump('kmeans_final',{'selected':chosen,'grid':summary,'selection_rule':'mean silhouette minus 0.5 standard deviation over three seeds'})
    fig,axes=plt.subplots(1,2,figsize=(10,4))
    axes[0].errorbar([r['k'] for r in summary],[r['mean'] for r in summary],yerr=[r['std'] for r in summary],marker='o')
    axes[0].set(xlabel='Clusters k',ylabel='Silhouette',title='Three-seed stability')
    for r in rows:
        if r['seed']==42:axes[1].plot(r['inertia_history'],label=f"k={r['k']}")
    axes[1].set(xlabel='Iteration',ylabel='Inertia',title='K-Means convergence');axes[1].legend();fig.tight_layout();fig.savefig(OUT/'kmeans_convergence.png',dpi=180);plt.close(fig)

def leave_out(R,ratio=.2,seed=42):
    rng=np.random.default_rng(seed);tr=np.zeros_like(R);te=np.zeros_like(R)
    for i in range(len(R)):
        ids=np.where(R[i]>0)[0];rng.shuffle(ids)
        if len(ids)<2:tr[i,ids]=1;continue
        n=max(1,int(len(ids)*ratio));te[i,ids[:n]]=1;tr[i,ids[n:]]=1
    return tr,te

def rec_metric(tr,te,S):
    cp,n=RC.cold_start_users(tr,te,S)
    return {'p10':RC.precision_at_k(tr,te,S),'r10':RC.recall_at_k(tr,te,S),'cold_p10':cp,'cold_users':n}

def recommend(d):
    R=D.build_matrix(d['inter'],len(d['users']),len(d['items']));tr,te=leave_out(R)
    W=np.zeros((len(R),len(R)))
    for a,b,w in D.social_edges(d['social'],len(R)):W[a,b]=W[b,a]=w
    spec=importlib.util.spec_from_file_location('baseline_rec',ROOT/'baseline/ml/recommend.py')
    original=importlib.util.module_from_spec(spec);spec.loader.exec_module(original)
    inner,validation=leave_out(tr,seed=43)
    searches=[]
    for alpha in [0,.05,.2,.6]:
        m=RC.SocialMF(epochs=40,alpha=alpha).fit(inner,W)
        searches.append({'alpha':alpha,**rec_metric(inner,validation,m.score(inner))})
    selected=max(searches,key=lambda r:(r['cold_p10'],r['p10']))['alpha']
    rows=[]
    models=[('popularity',RC.Popularity()),('itemknn',RC.ItemKNN()),('mf',RC.MF(epochs=40)),
            ('socialmf_original',original.SocialMF(epochs=40)),('socialmf_fixed',RC.SocialMF(epochs=40,alpha=selected)),
            ('socialmf_improved',SocialImproved(epochs=40,alpha=selected))]
    for name,m in models:
        t=time.perf_counter()
        m.fit(tr,W) if 'socialmf' in name else m.fit(tr)
        rows.append({'model':name,**rec_metric(tr,te,m.score(tr)),'elapsed_sec':time.perf_counter()-t})
        dump('recommend_final',{'seed':42,'inner_seed':43,'alpha_search':searches,'selected_alpha':selected,'results':rows})
    np.savez_compressed(OUT/'recommend_split.npz',train=tr,test=te)
    fig,ax=plt.subplots(figsize=(10,4));x=np.arange(len(rows))
    ax.bar(x-.18,[r['p10'] for r in rows],.35,label='Overall P@10');ax.bar(x+.18,[r['cold_p10'] for r in rows],.35,label='Cold P@10')
    ax.set_xticks(x,[r['model'] for r in rows],rotation=15,ha='right');ax.legend();fig.tight_layout();fig.savefig(OUT/'recommend_comparison.png',dpi=180);plt.close(fig)

def llm(d,live=False):
    sample=[]
    for label in ['normal','ad','abuse','privacy']:
        sample.extend([r for r in d['texts'] if r['label']==label][:10])
    spec=importlib.util.spec_from_file_location('baseline_llm',ROOT/'baseline/ml/llm_client.py')
    original=importlib.util.module_from_spec(spec);spec.loader.exec_module(original)
    clients=[('original_mock',original.LLMClient(backend='mock')),('fixed_mock',LLMClient(backend='mock'))]
    if live:clients.append(('deepseek_live',LLMClient()))
    results=[]
    for name,client in clients:
        predictions=[]
        # Bounded parallelism for 40 small, synthetic requests; no user text uploaded.
        from concurrent.futures import ThreadPoolExecutor
        t=time.perf_counter()
        with ThreadPoolExecutor(max_workers=4 if name=='deepseek_live' else 1) as pool:
            predictions=list(pool.map(client.moderate,[r['text'] for r in sample]))
        required=[(r,p) for r,p in zip(sample,predictions) if p['label']!='normal']
        trace=sum(bool(p.get('evidence')) and p['evidence'] in r['text'] for r,p in required)
        results.append({'name':name,'sample_size':len(sample),**score(np.array([r['label'] for r in sample]),np.array([p['label'] for p in predictions])),
                        'non_normal':len(required),'verbatim_evidence':trace,'trace_rate':trace/len(required) if required else None,
                        'fallback_count':sum(p.get('fallback',False) for p in predictions),
                        'elapsed_sec':time.perf_counter()-t,'predictions':[{'text_id':r['text_id'],'text':r['text'],'expected':r['label'],**p} for r,p in zip(sample,predictions)]})
        dump('llm_evaluation',{'sampling':'10 examples per label in supplied CSV order; same 40 across backends','results':results})

def performance():
    service=CampusService(ROOT,ROOT/'runtime/benchmark.sqlite3',llm=LLMClient(backend='mock'))
    # Same corrected ranking/explanation logic, same users, same k; only serving path differs.
    users=list(service.users)[:100];runs=[]
    for mode in ['before','batch_precomputed','cache_hit']:
        for warm in range(10):service.recommend(users[warm],10,optimized=mode!='before')
        if mode=='cache_hit':
            for uid in users:service.recommend(uid)
        service.timings.clear();rows=[]
        for i in range(300):
            u=users[i%len(users)]
            if mode!='cache_hit':service.cache.clear()
            t=time.perf_counter();result=service.recommend(u,10,optimized=mode!='before')
            rows.append((time.perf_counter()-t)*1000)
        runs.append({'mode':mode,'samples':300,'p50_ms':float(np.percentile(rows,50)),'p95_ms':float(np.percentile(rows,95)),
                     'phase_p95_ms':service.stats()['p95_ms'],'raw_total_ms':rows})
    before=[r['item_id'] for r in service.recommend('u0001',10,False)]
    after=[r['item_id'] for r in service.recommend('u0001',10,True)]
    dump('performance',{'clock':'perf_counter; in-process service latency, excludes HTTP/network/browser','equivalent_topk':before==after,
                        'warning':'phase percentiles are separate distributions and cannot be added','results':runs})

def dataset(d):
    from collections import Counter
    manifest={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in (ROOT/'data').glob('*.csv')}
    dump('dataset',{'rows':{k:len(v) for k,v in d.items()},'labels':dict(Counter(r['label'] for r in d['texts'])),
                    'label_source':dict(Counter(r['label_source'] for r in d['texts'])),
                    'noise_flags':sum(int(r['is_noise']) for r in d['inter']),
                    'limitation':'No paired independent annotations: Cohen kappa cannot be calculated from label_source. is_noise marks sampled rows, not injected misclicks.',
                    'sha256':manifest,'python':sys.version,'numpy':np.__version__,'platform':platform.platform()})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--live',action='store_true');p.add_argument('--only',default='all');a=p.parse_args()
    d=D.load_all(ROOT/'data');dataset(d)
    for name,fn in [('supervised',supervised),('cluster',clustering),('recommend',recommend),('llm',lambda d:llm(d,a.live)),('performance',lambda d:performance())]:
        if a.only in ('all',name):
            print('START',name,flush=True);fn(d);print('DONE',name,flush=True)
