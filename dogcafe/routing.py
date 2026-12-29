import os,runtime
from urllib.error import HTTPError
from guard import Breaker
from threading import BoundedSemaphore

class Router:
    def __init__(self):
        self.circuits={}
        self.slots=BoundedSemaphore(4)

    def run(self,provider,messages,tools,role='',trace=None,override=None):
        from guard import Busy
        primary=os.getenv('CAFE_MODEL','deepseek-chat')
        preferred=os.getenv('CAFE_REVIEW_MODEL') if role=='金毛' else None
        models=list(dict.fromkeys(filter(None,[override,preferred,primary,os.getenv('CAFE_BACKUP_MODEL')])))
        if not self.slots.acquire(False):raise Busy('模型并发已满')
        try:
            for i,model in enumerate(models):
                breaker=self.circuits.setdefault(model,Breaker())
                try:
                    response=breaker.run(runtime.guarded,provider,messages,tools,model)
                except OSError as e:
                    if isinstance(e,HTTPError) and e.code!=429 and e.code<500:raise
                    if trace is not None:trace.append(model+' 失败')
                    if i==len(models)-1:raise
                    continue
                if trace is not None:trace.append(model+' 成功')
                return response
        finally:self.slots.release()
