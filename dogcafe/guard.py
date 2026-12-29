import threading,time,runtime
from urllib.error import HTTPError

class Busy(OSError): pass

class Breaker:
    def __init__(self,clock=time.monotonic):
        self.clock=clock
        self.lock=threading.Lock()
        self.slots=threading.BoundedSemaphore(4)
        self.until=self.failures=self.epoch=0
        self.probing=False

    def run(self,fn,*args):
        if not self.slots.acquire(False): raise Busy('模型并发已满')
        try:
            with self.lock:
                if self.probing or self.clock()<self.until: raise Busy('模型熔断中')
                self.probing=bool(self.until)
                epoch=self.epoch
            failed=True
            try:
                value=fn(*args)
                failed=False
                return value
            except (runtime.BudgetExceeded,runtime.Stopped):
                failed=False
                raise
            except HTTPError as exc:
                failed=exc.code==429 or exc.code>=500
                raise
            finally:
                with self.lock:
                    if epoch==self.epoch:
                        self.failures=self.failures+1 if failed else 0
                        if failed and (self.probing or self.failures>=3):
                            self.until=self.clock()+20
                            self.epoch+=1
                        elif not failed:self.until=0
                        self.probing=False
        finally:self.slots.release()
