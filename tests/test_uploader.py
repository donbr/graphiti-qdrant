"""No embeddings or remote collections are used by these tests."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from qdrant_client.models import VectorParams, Distance
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import upload_to_qdrant as uploader


def client_with(vectors):
    return Mock(collection_exists=Mock(return_value=True),get_collection=Mock(return_value=SimpleNamespace(config=SimpleNamespace(params=SimpleNamespace(vectors=vectors)))))


@pytest.mark.parametrize('dim', [384,1536])
def test_matching(dim):
    client=client_with(VectorParams(size=dim,distance=Distance.COSINE))
    uploader.create_collection(client,'test',dim)
    client.create_collection.assert_not_called()


@pytest.mark.parametrize('vectors', [VectorParams(size=384,distance=Distance.COSINE),VectorParams(size=1536,distance=Distance.DOT),{'named':VectorParams(size=1536,distance=Distance.COSINE)},None])
def test_incompatible(vectors):
    client=client_with(vectors)
    with pytest.raises(ValueError,match='collection|Collection'):
        uploader.create_collection(client,'test',1536)
    client.create_collection.assert_not_called()


@pytest.mark.parametrize('model,dim', [('openai',1536),('fastembed',384)])
@pytest.mark.parametrize('dry_run', [True,False])
def test_main_validation_order(monkeypatch,model,dim,dry_run):
    client=client_with(VectorParams(size=dim,distance=Distance.COSINE))
    monkeypatch.setattr(uploader,'init_qdrant_client',lambda:client)
    embed=Mock(side_effect=lambda **k: (client.get_collection.assert_called(),object())[1])
    monkeypatch.setattr(uploader,'get_embeddings',embed)
    load=Mock(return_value=[]);monkeypatch.setattr(uploader,'load_documents',load)
    monkeypatch.setattr(sys,'argv',['upload','--embedding-model',model]+(['--dry-run'] if dry_run else []))
    uploader.main()
    if dry_run: embed.assert_not_called()
    else: embed.assert_called_once_with(model_type=model)
    client.get_collection.assert_called()


def test_mismatch_stops_before_embedding(monkeypatch):
    client=client_with(VectorParams(size=384,distance=Distance.COSINE))
    monkeypatch.setattr(uploader,'init_qdrant_client',lambda:client)
    embed=Mock();monkeypatch.setattr(uploader,'get_embeddings',embed)
    monkeypatch.setattr(sys,'argv',['upload','--dry-run'])
    with pytest.raises(SystemExit): uploader.main()
    embed.assert_not_called()


def test_hidden_filtering(tmp_path):
    (tmp_path/'manifest.json').write_text(json.dumps({'results':{'Source':{},'.hidden':{'page_count':1}}}))
    for name in ['Source','.hidden']:
        directory=tmp_path/name;directory.mkdir()
        (directory/'0000_Title.json').write_text(json.dumps({'content':'hello','content_length':5}))
        (directory/'.content-hashes.json').write_text('not a document')
        (directory/'manifest.json').write_text('{}')
    manifest={'results':{'Source':{'page_count':1},'.hidden':{'page_count':1}}}
    (tmp_path/'manifest.json').write_text(json.dumps(manifest))
    docs=uploader.load_documents(tmp_path)
    assert len(docs)==1
    assert docs[0].metadata['source_name']=='Source'
