"""Recommendation serving and persistent audit storage, independent of HTTP."""
import json
import sqlite3
import threading
import time
from copy import deepcopy
from collections import defaultdict
from pathlib import Path
import numpy as np
from ml import data as D
from ml.recommend import ItemKNN
from ml.llm_client import LLMClient


class CampusService:
    def __init__(self, root, db_path=None, llm=None, ttl=60):
        self.root = Path(root)
        self.data = D.load_all(self.root/'data')
        self.users = {u['user_id']: i for i, u in enumerate(self.data['users'])}
        self.R = D.build_matrix(self.data['inter'], len(self.users), len(self.data['items']))
        self.model = ItemKNN(topk=30).fit(self.R)
        self.scores = self.model.score(self.R)  # One batched multiplication at startup.
        self.S = self.model.S_.copy()
        for j in range(len(self.S)):
            keep = np.argsort(self.S[j])[::-1][:30]
            mask = np.zeros(len(self.S), bool); mask[keep] = True
            self.S[j, ~mask] = 0
        self.items = self.data['items']
        self.cache, self.timings, self.hits = {}, defaultdict(list), 0
        self.version, self.ttl = 0, ttl
        self.lock = threading.RLock()
        self.llm = llm or LLMClient()
        self.db_path = Path(db_path or self.root/'runtime/state.sqlite3')
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self.db() as db:
            db.execute('CREATE TABLE IF NOT EXISTS audits (id INTEGER PRIMARY KEY, user_id TEXT, text TEXT, result TEXT, created REAL)')
            db.execute('CREATE TABLE IF NOT EXISTS posts (id INTEGER PRIMARY KEY, owner TEXT, text TEXT, category TEXT, created REAL)')

    def db(self):
        return sqlite3.connect(self.db_path, timeout=10)

    def validate_user(self, user_id):
        if not isinstance(user_id, str) or not user_id:
            raise ValueError('user_id must be a non-empty string')
        if user_id not in self.users:
            raise ValueError('unknown user')

    def recommend(self, user_id, k=10, optimized=True):
        self.validate_user(user_id)
        if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= 50:
            raise ValueError('k must be 1..50')
        start = time.perf_counter()
        with self.lock:
            key = (self.version, user_id, k)
            cached = self.cache.get(key)
            if optimized and cached and cached[0] > time.monotonic():
                self.hits += 1
                self._record('cache_hit', start)
                return deepcopy(cached[1])
            i = self.users[user_id]
            t = time.perf_counter()
            scores = self.scores[i].copy() if optimized else self.model.score(self.R)[i].copy()
            self._record('score', t)
            pop = self.R.sum(axis=0)
            cold = self.R[i].sum() < 3 or np.max(scores) <= 0
            if cold:
                scores = pop.copy()
            cand = [int(j) for j in np.argsort(scores)[::-1] if self.R[i,j] == 0]
            out = []
            t = time.perf_counter()
            for j in cand[:k]:
                it = self.items[j]
                if cold:
                    evidence = {'type': 'popularity', 'train_users': int(pop[j])}
                    reason = f'历史交互较少，按热度推荐：{int(pop[j])}位用户交互过此内容。'
                else:
                    contrib = self.R[i] * self.S[:,j]
                    source = int(np.argmax(contrib))
                    evidence = {'type': 'item_similarity', 'source_item_id': self.items[source]['item_id'],
                                'similarity': float(self.S[source,j]), 'source_in_history': bool(self.R[i,source])}
                    reason = f'你读过《{self.items[source]["title"]}》，与本条的协同相似度为{self.S[source,j]:.3f}。'
                out.append({**it, 'score': round(float(scores[j]), 6), 'reason': reason,
                            'reason_evidence': evidence, 'algorithm': 'popularity' if cold else 'itemknn'})
            with self.db() as db:
                posts = db.execute('SELECT id,owner,text,category FROM posts WHERE owner != ? ORDER BY created DESC LIMIT ?', (user_id,k)).fetchall()
            # The UI explicitly identifies a separate recent-approved-content policy.
            recent = [{'item_id': f'p{row[0]}', 'owner_id': row[1], 'title': row[2], 'category': row[3],
                       'score': None, 'reason': '新发布且通过审核的校园内容，按发布时间展示。',
                       'reason_evidence': {'type':'approved_recent','post_id':row[0]},
                       'algorithm':'approved_recent'} for row in posts]
            out = (recent[:2] + out)[:k]
            self._record('ranking_explanation', t)
            if optimized:
                self.cache[key] = (time.monotonic()+self.ttl, out)
                if len(self.cache) > 2000:
                    self.cache = {key:self.cache[key]}
            self._record('total', start)
            return deepcopy(out) if optimized else out

    def _record(self, name, start):
        values = self.timings[name]
        values.append((time.perf_counter()-start)*1000)
        if len(values)>5000:
            del values[:1000]

    def batch(self, user_ids, k=10):
        if not isinstance(user_ids,list) or not 1 <= len(user_ids) <= 100:
            raise ValueError('1..100 user_ids required')
        if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= 50:
            raise ValueError('k must be 1..50')
        for uid in user_ids:
            self.validate_user(uid)
        # Preserve input order while scoring repeated users only once.
        return {u:self.recommend(u,k) for u in dict.fromkeys(user_ids)}

    def publish(self, user_id, text, category='课程资料'):
        self.validate_user(user_id)
        if not isinstance(text,str) or not 4 <= len(text.strip()) <= 2000:
            raise ValueError('text length must be 4..2000')
        if not isinstance(category, str) or category not in {x['category'] for x in self.items}:
            raise ValueError('unknown category')
        text = text.strip()
        result = self.llm.moderate(text)
        approved = result['label']=='normal'
        with self.lock, self.db() as db:
            cursor = db.execute('INSERT INTO audits(user_id,text,result,created) VALUES(?,?,?,?)',
                       (user_id,text,json.dumps(result,ensure_ascii=False),time.time()))
            audit_id = cursor.lastrowid
            if approved:
                db.execute('INSERT INTO posts(owner,text,category,created) VALUES(?,?,?,?)',
                           (user_id,text,category,time.time()))
            # Keep readers locked until storage is committed; failed writes must
            # not advance the version or discard valid cached recommendations.
            db.commit()
            if approved:
                self.version += 1
                self.cache.clear()
        return {'audit_id':audit_id, 'audit':result,'published':approved}

    def audits(self, limit=20):
        if not 1 <= limit <= 200:
            raise ValueError('limit must be 1..200')
        with self.db() as db:
            rows=db.execute('SELECT id,user_id,text,result,created FROM audits ORDER BY id DESC LIMIT ?', (limit,)).fetchall()
        return [{'id':r[0],'user_id':r[1],'text':r[2],**json.loads(r[3]),'created':r[4]} for r in rows]

    def stats(self):
        return {'users':len(self.users),'items':len(self.items),'interactions':len(self.data['inter']),
                'llm_backend':self.llm.backend,'llm_model':self.llm.model,'cache_size':len(self.cache),
                'cache_hits':self.hits,'version':self.version,
                'p95_ms':{k:round(float(np.percentile(v,95)),4) for k,v in self.timings.items() if v}}
