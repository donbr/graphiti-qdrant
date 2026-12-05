"""Exercise both MCP protocols offline with controlled embedding/store boundaries."""
import importlib
import re
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from fastmcp import Client
from langchain_core.documents import Document
from scripts.assess_mcp_quality import load_baseline

BASELINE = load_baseline()


@pytest.fixture(params=['platform_docs_server','platform_docs_fastembed_server'])
def server(request,monkeypatch):
    module=importlib.import_module(request.param)
    store=Mock()
    monkeypatch.setattr(module,'get_vector_store',lambda:store)
    return module.mcp,store


def doc(source='Anthropic',index=0):
    return Document(page_content='content',metadata=dict(title=f'Title {index}',source_name=source,source_url='https://example.com',doc_id=str(index)))


async def call(server,tool,params):
    mcp,_=server
    async with Client(mcp) as client:
        result=await client.call_tool(tool,params)
        return result.content[0].text


async def test_tools(server):
    async with Client(server[0]) as client:
        assert await client.ping()
        assert {t.name for t in await client.list_tools()}=={'search_docs','list_sources'}


async def test_list_sources_all_counts_and_pagination(server):
    points=[SimpleNamespace(payload={'metadata':{'source_name':name}}) for name,count in BASELINE['sources'].items() for _ in range(count)]
    server[1].client.scroll.side_effect=[(points[:100],100),(points[100:],None)]
    text=await call(server,'list_sources',{})
    counts=dict((name,int(count)) for name,count in re.findall(r'^(\w+)\s+(\d+)\s*$',text,re.M))
    assert counts.pop('TOTAL')==BASELINE['total']
    assert counts==BASELINE['sources']
    assert server[1].client.scroll.call_args_list[1].kwargs['offset']==100


@pytest.mark.parametrize('k,expected',[(-1,1),(0,1),(1,1),(3,3),(100,20)])
async def test_search_count_format_and_every_source(server,k,expected):
    server[1].similarity_search.return_value=[doc(index=i) for i in range(expected)]
    text=await call(server,'search_docs',{'query':'authentication','k':k})
    assert f'Found {expected} results' in text
    assert re.findall(r'^Source: (.+)$',text,re.M)==['Anthropic']*expected
    assert re.findall(r'Result (\d+)/\d+',text)==[str(i) for i in range(1,expected+1)]
    for field in ['Title:','URL:','Doc ID:','Content Preview']:
        assert text.count(field)==expected
    assert server[1].similarity_search.call_args.kwargs['k']==expected


@pytest.mark.parametrize('source',list(BASELINE['sources']))
async def test_indexed_filter(server,source):
    server[1].similarity_search.return_value=[doc(source,i) for i in range(3)]
    text=await call(server,'search_docs',{'query':'test','source':source,'k':3})
    assert re.findall(r'^Source: (.+)$',text,re.M)==[source]*3
    condition=server[1].similarity_search.call_args.kwargs['filter'].must[0]
    assert condition.key=='metadata.source_name'
    assert condition.match.value==source


async def test_fallback_filters_every_result_and_caps_count(server):
    server[1].similarity_search.side_effect=[RuntimeError('Index required'),[doc('LangChain'),doc(),doc('Zep'),doc(),doc()]]
    text=await call(server,'search_docs',{'query':'test','source':'Anthropic','k':2})
    assert re.findall(r'^Source: (.+)$',text,re.M)==['Anthropic','Anthropic']
    assert 'Found 2 results' in text
    assert server[1].similarity_search.call_args.kwargs['k']==6


async def test_fallback_no_matching_source(server):
    server[1].similarity_search.side_effect=[RuntimeError('Index required'),[doc('Zep')]]
    text=await call(server,'search_docs',{'query':'test','source':'Missing'})
    assert text.startswith('No results found')
    assert 'Source:' not in text


async def test_empty_invalid_and_errors(server):
    assert 'query must not be empty' in await call(server,'search_docs',{'query':' '})
    server[1].similarity_search.assert_not_called()
    server[1].similarity_search.return_value=[]
    assert (await call(server,'search_docs',{'query':'test','source':'Missing'})).startswith('No results found')
    server[1].similarity_search.side_effect=RuntimeError('backend unavailable')
    assert (await call(server,'search_docs',{'query':'test'}))=='Error during search: backend unavailable'
    server[1].client.scroll.side_effect=RuntimeError('backend unavailable')
    assert (await call(server,'list_sources',{}))=='Error retrieving source counts: backend unavailable'
