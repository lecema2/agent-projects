"""Durable per-job request accounting. No prompts, credentials or completions."""
from contextvars import ContextVar
from contextlib import contextmanager
from time import perf_counter,time

current=ContextVar('current',default=None)
class BudgetExceeded(Exception): pass
class Stopped(Exception): pass

def init(sql):
    sql("""CREATE TABLE IF NOT EXISTS attempts(
        id INTEGER PRIMARY KEY, job INTEGER, role TEXT, model TEXT,
        started INTEGER, outcome TEXT, ms INTEGER, tokens INTEGER)""")
    sql('CREATE INDEX IF NOT EXISTS attempt_job ON attempts(job,id)')
    sql("UPDATE attempts SET outcome='结果未知' WHERE outcome='请求中'")
    sql("""UPDATE jobs SET state=CASE state
        WHEN '暂停中' THEN '已暂停' WHEN '取消中' THEN '已取消'
        ELSE '中断' END WHERE state IN ('运行中','暂停中','取消中')""")

@contextmanager
def scope(sql,job,role):
    token=current.set((sql,job,role))
    try:yield
    finally:current.reset(token)

def guarded(provider,messages,tools,model):
    ctx=current.get()
    if not ctx:return provider(messages,tools,model)
    sql,job,role=ctx
    result=sql("""INSERT INTO attempts(job,role,model,started,outcome)
        SELECT id,?,?,?,'请求中' FROM jobs WHERE id=? AND state='运行中'
        AND (SELECT COUNT(*) FROM attempts WHERE job=?) <
        COALESCE(json_extract(data,'$.budget'),24) RETURNING id""",
        role,model,round(time()*1000),job,job)
    if not result:
        if sql('SELECT state FROM jobs WHERE id=?',job)!=[('运行中',)]:raise Stopped
        raise BudgetExceeded
    start=perf_counter()
    tokens=None
    status='失败'
    try:
        value=provider(messages,tools,model)
        tokens=(value.get('usage') or {}).get('total_tokens')
        if type(tokens)!=int or tokens<0:tokens=None
        status='已返回'
        return value
    except Exception as ex:
        status=type(ex).__name__+str(getattr(ex,'code',''))
        raise
    finally:
        sql('UPDATE attempts SET outcome=?,ms=?,tokens=? WHERE id=?',
            status,round(1000*(perf_counter()-start)),tokens,result[0][0])

def recent(sql):
    jobs=sql('SELECT * FROM jobs ORDER BY id DESC LIMIT 40')
    import json
    ledger={}
    for j,role,model,started,status,ms,tokens in sql(
        """SELECT job,role,model,started,outcome,ms,tokens FROM attempts
        WHERE job IN (SELECT id FROM jobs ORDER BY id DESC LIMIT 40) ORDER BY id"""):
        ledger.setdefault(j,[]).append(dict(role=role,model=model,at=started,status=status,ms=ms,tokens=tokens))
    return [(i,t,s,dict(json.loads(d),calls=ledger.get(i,[]))) for i,t,s,d in jobs]

