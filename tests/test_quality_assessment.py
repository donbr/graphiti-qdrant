"""Fixtures validate quality calculations without Qdrant or embedding calls."""
import json
from datetime import datetime,timezone
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from scripts import assess_mcp_quality as quality


def point(i,source='Source'):
    return SimpleNamespace(id=i,payload={'metadata':dict(title='title',source_name=source,doc_id=str(i),content_length=5)})


def paginated():
    return Mock(scroll=Mock(side_effect=[([point(i) for i in range(100)],'next'),([point(i) for i in range(100,400)],None)]))


def test_baselines(tmp_path):
    baseline=quality.load_baseline()
    assert baseline['total']==5083
    path=tmp_path/'baseline.json'
    data=dict(schema_version=1,observed_at='2026-12-05',sources={'Source':2},total=2)
    path.write_text(json.dumps(data))
    loaded=quality.load_baseline(path)
    client=Mock(scroll=Mock(return_value=([point(0),point(1)],None)))
    assert quality.check_completeness(client,'test',loaded)['pass']
    data['total']=3;path.write_text(json.dumps(data))
    with pytest.raises(ValueError): quality.load_baseline(path)


def test_missing_and_unexpected_sources():
    client=Mock(scroll=Mock(return_value=([point(0,'Unexpected')],None)))
    result=quality.check_completeness(client,'test',dict(sources={'Source':1},total=1,observed_at='2026-12-05'))
    assert not result['pass']
    assert result['missing_sources']==['Source']
    assert result['unexpected_sources']==['Unexpected']


def test_reservoir_crosses_pages_and_is_reproducible():
    first=quality.reservoir_sample(paginated(),'test')
    second=quality.reservoir_sample(paginated(),'test')
    assert [p.id for p in first]==[p.id for p in second]
    assert len(first)==20
    assert any(p.id>=100 for p in first)
    assert any(p.id<100 for p in first)


def test_integrity_empty_and_missing():
    assert not quality.check_data_integrity(Mock(scroll=Mock(return_value=([],None))),'test')['pass']
    broken=point(0);broken.payload['metadata'].pop('title')
    result=quality.check_data_integrity(Mock(scroll=Mock(return_value=([broken],None))),'test')
    assert not result['pass']
    assert result['issues'][0]['missing_field']=='title'
    assert quality.check_data_integrity(paginated(),'test')['pass']


def test_recency_per_collection_and_utc(tmp_path):
    records=[dict(collection_name='a',timestamp='2026-12-04T18:00:00-08:00',status='success'),
             dict(collection_name='b',timestamp='2026-01-01T00:00:00',status='no_deltas'),
             dict(collection_name='b',timestamp='2026-12-05T00:00:00Z',status='error'),
             dict(collection_name='b',timestamp='2026-12-05T00:00:00Z',status='partial')]
    (tmp_path/'audit_trail.jsonl').write_text('\n'.join(map(json.dumps,records))+'\nmalformed')
    now=datetime(2026,12,5,12,tzinfo=timezone.utc)
    a=quality.check_recency('a',tmp_path,now)
    assert a['pass'] and a['last_run']=='2026-12-05T02:00:00+00:00'
    assert not quality.check_recency('b',tmp_path,now)['pass']
    assert not quality.check_recency('missing',tmp_path,now)['pass']


def test_overlap_is_diagnostic(monkeypatch):
    import langchain_openai
    import langchain_community.embeddings
    monkeypatch.setattr(langchain_openai,'OpenAIEmbeddings',lambda **k:Mock(embed_query=Mock(return_value=[0.])))
    monkeypatch.setattr(langchain_community.embeddings,'FastEmbedEmbeddings',lambda **k:Mock(embed_query=Mock(return_value=[0.])))
    client=Mock(query_points=Mock(side_effect=[SimpleNamespace(points=[point(1)]),SimpleNamespace(points=[point(2)])]))
    result=quality.check_cross_server_consistency(client)
    assert result['diagnostic'] and 'pass' not in result
    assert result['overlap_count']==0
