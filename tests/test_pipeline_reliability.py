"""Offline regressions for invocation outputs and source selection."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import run_pipeline as pipeline
import split_llms_pages as splitter


@pytest.fixture
def outputs(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, 'DELTA_DIR', tmp_path)
    return tmp_path


@pytest.mark.parametrize('stage,file,args', [
    ('run_change_detector', 'changed_sources.json', ()),
    ('run_incremental_processor', 'delta_pages.json', (['LangChain'],)),
    ('run_qdrant_sync', 'sync_report.json', ('delta.json', 'test', 'openai')),
])
@pytest.mark.parametrize('exit_code', [0, 1])
def test_stale_output_rejected(outputs, monkeypatch, stage, file, args, exit_code):
    (outputs / file).write_text('{}')
    monkeypatch.setattr(pipeline.subprocess, 'run', lambda *a, **k: SimpleNamespace(returncode=exit_code, stdout='', stderr=''))
    assert getattr(pipeline, stage)(*args)['exit_code'] != 0
    assert not (outputs / file).exists()


@pytest.mark.parametrize('payload', ['{broken', '{}', '{"changed_sources": "bad"}'])
def test_malformed_manifest(outputs, monkeypatch, payload):
    def run(*a, **k):
        (outputs / 'changed_sources.json').write_text(payload)
        return SimpleNamespace(returncode=0, stdout='', stderr='')
    monkeypatch.setattr(pipeline.subprocess, 'run', run)
    assert pipeline.run_change_detector()['exit_code'] == 1


@pytest.mark.parametrize('usable', [True, False])
def test_partial_and_all_failure(outputs, monkeypatch, usable):
    def run(*a, **k):
        (outputs / 'changed_sources.json').write_text(json.dumps(dict(
            changed_sources=[{'source': 'LangChain'}] if usable else [],
            unchanged_sources=[], failed_sources=[{'source': 'bad', 'error': '404'}], total_sources=2)))
        return SimpleNamespace(returncode=1, stdout='', stderr='404')
    monkeypatch.setattr(pipeline.subprocess, 'run', run)
    result = pipeline.run_change_detector()
    assert result['exit_code'] == (0 if usable else 1)
    assert result['failed_sources'] == [{'source': 'bad', 'error': '404'}]
    if usable:
        assert result['usable_sources'] == ['LangChain']
        assert result['failed_sources'][0]['error'] == '404'


@pytest.mark.parametrize('mode,selected', [('full', ['LangChain','Zep']), ('incremental', ['LangChain'])])
def test_source_selection_and_deletion_sync(monkeypatch, mode, selected):
    monkeypatch.setattr(pipeline, 'run_change_detector', lambda **k: dict(exit_code=0, usable_sources=['LangChain','Zep'], changed_sources=['LangChain'], failed_sources=[{'source':'bad'}]))
    processor = Mock(return_value=dict(exit_code=0,total_deltas=1,new_pages=0,modified_pages=0,deleted_pages=1,delta_manifest_path='delta'))
    sync = Mock(return_value={'exit_code':0})
    monkeypatch.setattr(pipeline, 'run_incremental_processor', processor)
    monkeypatch.setattr(pipeline, 'run_qdrant_sync', sync)
    result = pipeline.execute_agent_sequence(mode, 'test', 'openai')
    processor.assert_called_once_with(changed_sources=selected, full=(mode=='full'))
    sync.assert_called_once()
    assert result['status'] == 'partial'


def test_deletions_in_processor_total(outputs, monkeypatch):
    def run(*a, **k):
        manifest = dict(summary=dict(new=0, modified=0, deleted=1, unchanged=0, embeddings_saved=0), pages=dict(new=[], modified=[], deleted=[{'doc_id':'gone'}]))
        (outputs/'delta_pages.json').write_text(json.dumps(manifest))
        return SimpleNamespace(returncode=0,stdout='',stderr='')
    monkeypatch.setattr(pipeline.subprocess, 'run', run)
    assert pipeline.run_incremental_processor(['LangChain'])['total_deltas'] == 1


def test_original_deltas_survive_hash_update(tmp_path, monkeypatch):
    raw=tmp_path/'raw'; pages=tmp_path/'interim'/'pages'
    source=raw/'LangChain'; source.mkdir(parents=True)
    monkeypatch.setattr(splitter,'RAW_DIR',raw)
    monkeypatch.setattr(splitter,'OUTPUT_DIR',pages)
    (source/'llms-full.txt').write_text('# Hello\nSource: https://example.com\n\nfirst')
    result=splitter.process_source('LangChain',with_deltas=True)
    manifest=splitter.generate_delta_manifest({'LangChain':result['delta_details']},pages)
    assert manifest['summary']['new']==1
    assert splitter.process_source('LangChain',with_deltas=True)['deltas']['unchanged']==1
    (source/'llms-full.txt').write_text('# Hello\nSource: https://example.com\n\nchanged')
    monkeypatch.setattr(sys,'argv',['split','--with-deltas','--sources','LangChain'])
    assert splitter.main()==0
    manifest=json.loads((pages.parent/'delta/delta_pages.json').read_text())
    assert manifest['summary']['modified']==1
    full=splitter.process_source('LangChain',with_deltas=True,full=True)
    assert full['deltas']['modified']==1


def test_error_does_not_replace_success_state(outputs,monkeypatch):
    monkeypatch.setattr(pipeline,'STATE_DIR',outputs)
    state=outputs/'last_successful_run.json';state.write_text('preserved')
    pipeline.persist_pipeline_state(dict(mode='full',status='error',agents={'error':'failed'}),'test')
    assert state.read_text()=='preserved'
    assert 'failed' in (outputs/'audit_trail.jsonl').read_text()
