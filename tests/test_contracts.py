import sys,json,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'.deps'),str(ROOT)]
import numpy as np
import pytest
from ml.llm_client import LLMClient
from ml.recommend import SocialMF
from ml.supervised import LogisticRegression
from ml.cluster import kmeans
from app.service import CampusService


def test_mean_gradient_does_not_depend_on_duplicating_dataset():
    X=np.array([[0.,1.],[1.,0.],[1.,1.],[0.,0.]])
    y=np.array([0,1,1,0])
    a=LogisticRegression(epochs=20).fit(X,y)
    b=LogisticRegression(epochs=20).fit(np.tile(X,(3,1)),np.tile(y,3))
    assert np.allclose(a.predict_proba(X),b.predict_proba(X))
    assert a.loss_history_[-1]<a.loss_history_[0]


def test_social_regularization_brings_connected_users_closer():
    R=np.zeros((4,3));W=np.ones((4,4))-np.eye(4)
    a=SocialMF(epochs=5,alpha=0).fit(R,W)
    b=SocialMF(epochs=5,alpha=.6).fit(R,W)
    def energy(m):return sum(np.sum((m.P_[i]-m.P_[j])**2) for i in range(4) for j in range(4))
    assert energy(b)<energy(a)


def test_kmeans_converges_and_objective_is_monotonic():
    X=np.array([[0,0],[.1,0],[8,8],[8.1,8]])
    history=[];labels,centers,inertia=kmeans(X,2,history=history)
    assert len(set(labels))==2
    assert inertia<.1
    assert all(b<=a+1e-9 for a,b in zip(history,history[1:]))


@pytest.mark.parametrize('raw',[ '{"label":"bad","confidence":0.9,"evidence":"a"}',
    '{"label":"ad","confidence":true,"evidence":"加微信"}',
    '{"label":"ad","confidence":1.5,"evidence":"加微信"}',
    '{"label":"ad","confidence":0.8,"evidence":"不存在"}', '[]'])
def test_invalid_json_retries_and_visible_fallback(raw):
    client=LLMClient(backend='deepseek',retries=1)
    client.chat=lambda *a,**kw:raw
    r=client.moderate('免费的资料加微信来领取')
    assert r['source']=='mock' and r['fallback'] and r['attempts']==2
    assert r['evidence'] in '免费的资料加微信来领取'


def test_retry_can_recover_valid_model_json():
    client=LLMClient(backend='deepseek',retries=1)
    answers=iter(['oops',json.dumps({'label':'ad','confidence':.9,'evidence':'加微信'})])
    client.chat=lambda *a,**kw:next(answers)
    r=client.moderate('资料免费领，加微信')
    assert r['source']=='deepseek' and not r['fallback'] and r['attempts']==2
    assert r['evidence_start']==6


def test_missing_key_skips_network_and_retries(monkeypatch):
    monkeypatch.delenv('LLM_IMPORT_CLAUDE', raising=False)
    client = LLMClient(backend='deepseek', api_key=' ')
    def unexpected(*args, **kwargs):
        pytest.fail('missing key must not send a network request')
    monkeypatch.setattr('urllib.request.urlopen', unexpected)
    result = client.moderate('加微信领取资料')
    assert result['fallback'] and result['attempts'] == 1
    assert result['fallback_reason'] == 'MissingAPIKey'
    assert 'LLM_API_KEY' in result['fallback_message']
    assert client.calls == 0


@pytest.mark.parametrize('status,word,attempts', [(401, '身份验证', 1), (403, '身份验证', 1), (429, '限流', 2), (503, '服务返回异常', 2)])
def test_online_errors_have_safe_actionable_messages(status, word, attempts, monkeypatch):
    import urllib.error
    client = LLMClient(backend='deepseek', retries=1)
    def fail(*args, **kwargs):
        raise urllib.error.HTTPError('https://example.invalid/secret', status, 'private-key', {}, None)
    monkeypatch.setattr(client, 'chat', fail)
    monkeypatch.setattr('ml.llm_client.time.sleep', lambda _: None)
    result = client.moderate('加微信领取资料')
    assert result['fallback'] and result['attempts'] == attempts
    assert word in result['fallback_message']
    assert 'private-key' not in json.dumps(result) and 'secret' not in json.dumps(result)


def test_online_timeout_shows_network_hint(monkeypatch):
    client = LLMClient(backend='deepseek', retries=0)
    def fail(*args, **kwargs): raise TimeoutError('private error')
    monkeypatch.setattr(client, 'chat', fail)
    result = client.moderate('一起学习')
    assert result['fallback'] and '检查网络' in result['fallback_message']


def test_unread_filter_cache_invalidation_and_persistence(tmp_path):
    svc=CampusService(ROOT,tmp_path/'state.db',llm=LLMClient(backend='mock'))
    for uid in list(svc.users)[::17]:
        i=svc.users[uid]
        for r in svc.recommend(uid):
            j=int(r['item_id'][1:])-1
            assert svc.R[i,j]==0
            if r['reason_evidence']['type']=='item_similarity':
                src=int(r['reason_evidence']['source_item_id'][1:])-1
                assert svc.R[i,src]>0
        assert svc.recommend(uid)==svc.recommend(uid,optimized=False)
    svc.recommend('u0001');assert svc.cache
    blocked=svc.publish('u0001','专业代写作业包过')
    assert not blocked['published']
    r=svc.publish('u0001','今晚图书馆自习，有人一起吗')
    assert r['published'] and not svc.cache
    assert any(x['item_id'].startswith('p') for x in svc.recommend('u0002'))
    again=CampusService(ROOT,tmp_path/'state.db',llm=LLMClient(backend='mock'))
    assert len(again.audits())==2
    assert len(again.batch(['u0001','u0002']))==2
    with pytest.raises(ValueError):again.recommend('u0001',-1)


def test_http_end_to_end(tmp_path,monkeypatch):
    from fastapi.testclient import TestClient
    from app import main
    monkeypatch.setattr(main,'service',CampusService(ROOT,tmp_path/'http.db',llm=LLMClient(backend='mock')))
    with TestClient(main.app) as c:
        assert c.get('/').status_code==200
        assert c.post('/api/login',json={'user_id':'u0001'}).status_code==200
        assert c.get('/api/recommend?user_id=u0001&k=-1').status_code==422
        assert c.get('/api/recommend?user_id=invalid').status_code==400
        r=c.post('/api/publish',json={'user_id':'u0001','text':'明天七点在图书馆一起学习'})
        assert r.json()['published']
        assert any(x['item_id'].startswith('p') for x in c.get('/api/recommend?user_id=u0002').json())
        assert c.post('/api/recommend/batch',json={'user_ids':['u0001','u0002']}).status_code==200
        assert len(c.get('/api/audit').json())==1


def test_invalid_user_id_types_return_client_errors(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app import main
    svc = CampusService(ROOT, tmp_path/'invalid-users.db', llm=LLMClient(backend='mock'))
    monkeypatch.setattr(main, 'service', svc)
    with TestClient(main.app) as client:
        for uid in [None, True, 1, 1.5, [], {}, '']:
            assert client.post('/api/login', json={'user_id': uid}).status_code == 400
            assert client.post('/api/publish', json={'user_id': uid, 'text': '一起去图书馆学习'}).status_code == 400
            with pytest.raises(ValueError):
                svc.recommend(uid)
        assert client.post('/api/login', json={}).status_code == 400
        assert client.post('/api/login', json={'user_id': 'missing'}).status_code == 404
    assert svc.audits() == []


def test_batch_boundaries_and_duplicates(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app import main
    svc = CampusService(ROOT, tmp_path/'batch.db', llm=LLMClient(backend='mock'))
    monkeypatch.setattr(main, 'service', svc)
    calls = []
    recommend = svc.recommend
    def counted(uid, k=10):
        calls.append(uid)
        return recommend(uid, k)
    monkeypatch.setattr(svc, 'recommend', counted)
    with TestClient(main.app) as client:
        for ids in [None, [], 'u0001', {}, ['u0001']*101,
                    ['u0001', []], ['u0001', {}], [None], [True], ['missing']]:
            assert client.post('/api/recommend/batch', json={'user_ids': ids}).status_code == 400
        for k in [None, True, 0, 51, 1.5, '10', [], {}]:
            assert client.post('/api/recommend/batch', json={'user_ids': ['u0001'], 'k': k}).status_code == 400
        assert calls == []  # Reject the whole request before scoring any user.
        result = client.post('/api/recommend/batch', json={'user_ids': ['u0002', 'u0003', 'u0002'], 'k': 1})
        assert result.status_code == 200
        assert list(result.json()) == ['u0002', 'u0003']
        assert calls == ['u0002', 'u0003']
        assert all(len(items) <= 1 for items in result.json().values())
        assert result.json() == {uid: recommend(uid, 1) for uid in ['u0002', 'u0003']}
        calls.clear()
        result = client.post('/api/recommend/batch', json={'user_ids': list(svc.users)[:100], 'k': 50})
        assert result.status_code == 200 and len(result.json()) == 100
        assert len(calls) == 100
        assert all(len(items) <= 50 for items in result.json().values())


def test_recommendation_results_cannot_mutate_cache(tmp_path):
    from copy import deepcopy
    svc = CampusService(ROOT, tmp_path/'cache-copy.db', llm=LLMClient(backend='mock'))
    assert svc.publish('u0001', '今晚图书馆自习，有人一起吗')['published']
    first = svc.recommend('u0002')
    expected = deepcopy(first)
    assert first
    first[0]['title'] = 'changed'
    first[0]['reason_evidence']['post_id'] = -1
    first.clear()
    cached = svc.recommend('u0002')
    assert cached == expected
    cached[0]['reason_evidence'].clear()
    cached.append({'item_id': 'fake'})
    assert svc.recommend('u0002') == expected
    assert svc.hits == 2


def test_failed_publish_preserves_version_and_cache(tmp_path, monkeypatch):
    from contextlib import contextmanager
    import sqlite3
    svc = CampusService(ROOT, tmp_path/'failed-commit.db', llm=LLMClient(backend='mock'))
    svc.recommend('u0002')
    previous = dict(svc.cache)
    real_db = svc.db
    class FailedCommit:
        def __init__(self, db): self.db = db
        def execute(self, *args): return self.db.execute(*args)
        def commit(self): raise sqlite3.OperationalError('simulated commit failure')
    @contextmanager
    def failed_db():
        with real_db() as db:
            yield FailedCommit(db)
    monkeypatch.setattr(svc, 'db', failed_db)
    with pytest.raises(sqlite3.OperationalError):
        svc.publish('u0001', '今晚图书馆自习，有人一起吗')
    assert svc.version == 0 and svc.cache == previous
    with real_db() as db:
        assert db.execute('SELECT COUNT(*) FROM posts').fetchone()[0] == 0
        assert db.execute('SELECT COUNT(*) FROM audits').fetchone()[0] == 0


def test_concurrent_publish_and_recommend_keep_cache_consistent(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    svc = CampusService(ROOT, tmp_path/'concurrent.db', llm=LLMClient(backend='mock'))
    svc.recommend('u0002')
    barrier = Barrier(6)
    def work(index):
        barrier.wait(timeout=10)
        if index < 3:
            return svc.publish('u0001', f'今晚图书馆自习，有人一起吗 {index}')
        return svc.recommend('u0002')
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(work, range(6)))
    assert all(result['published'] for result in results[:3])
    assert svc.version == 3
    assert len(svc.audits()) == 3
    with svc.db() as db:
        assert db.execute('SELECT COUNT(*) FROM posts').fetchone()[0] == 3
    current = svc.recommend('u0002')
    assert svc.recommend('u0002', optimized=False) == current
    assert all(key[0] == svc.version for key in svc.cache)


def test_cache_ttl_boundary_and_publish_invalidation(tmp_path, monkeypatch):
    from app import service as service_module
    clock = [1000.0]
    monkeypatch.setattr(service_module.time, 'monotonic', lambda: clock[0])
    svc = CampusService(ROOT, tmp_path/'ttl.db', llm=LLMClient(backend='mock'), ttl=60)
    before = svc.recommend('u0002')
    key = (svc.version, 'u0002', 10)
    assert svc.cache[key][0] == 1060.0
    clock[0] = 1059.999
    assert svc.recommend('u0002') == before and svc.hits == 1
    clock[0] = 1060.0
    assert svc.recommend('u0002') == before
    assert svc.hits == 1 and svc.cache[key][0] == 1120.0
    assert len(svc.timings['total']) == 2

    version = svc.version
    rejected = svc.publish('u0001', '专业代写作业包过')
    assert not rejected['published']
    assert svc.version == version and key in svc.cache
    assert svc.recommend('u0002') == before and svc.hits == 2

    approved = svc.publish('u0001', '今晚图书馆自习，有人一起吗')
    assert approved['published']
    assert svc.version == version + 1 and not svc.cache
    after = svc.recommend('u0002')
    assert any(item['item_id'].startswith('p') for item in after)
    assert key not in svc.cache
    assert (svc.version, 'u0002', 10) in svc.cache
    assert svc.hits == 2
