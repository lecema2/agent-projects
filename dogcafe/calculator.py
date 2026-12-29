import os
"""Bounded arithmetic interpreter. Only Decimal values enter the evaluator."""
import ast,json,operator,sys,subprocess
from decimal import Decimal,localcontext
from pathlib import Path

OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv}
NAMES={'sales':'销售分','raw':'原始分','buyers':'去重人数','duplicate':'重复分','refund':'剔除退款分'}

def calculate(expr,values):
    if not isinstance(expr,str) or not 1<=len(expr)<=100:raise ValueError
    tree=ast.parse(expr,mode='eval')
    if len(list(ast.walk(tree)))>40:raise ValueError
    def visit(node):
        if isinstance(node,ast.Constant) and type(node.value)==int and abs(node.value)<=10**9:
            return Decimal(node.value)
        if isinstance(node,ast.Name) and node.id in NAMES:return Decimal(values[node.id])
        if isinstance(node,ast.BinOp) and type(node.op) in OPS:
            return OPS[type(node.op)](visit(node.left),visit(node.right))
        raise ValueError
    with localcontext() as ctx:
        ctx.prec=24
        return str(visit(tree.body))

def docker_command():
    return ['docker','run','--rm','--pull=never','-i','--network=none','--read-only',
            '--user=10001:10001','--cap-drop=ALL','--security-opt=no-new-privileges:true',
            '--memory=96m','--cpus=0.5','--pids-limit=16','--stop-timeout=1','dogcafe-formula:v10']

def isolated(expr,facts):
    args=[sys.executable,'-I','-S',str(Path(__file__).resolve())]
    payload=json.dumps([expr,{k:facts[v] for k,v in NAMES.items()}])
    container=os.getenv('CAFE_FORMULA_DOCKER')=='1'
    if container:args=docker_command()
    p=subprocess.run(args,input=payload.encode(),capture_output=True,timeout=15 if container else 3)
    if container and p.returncode not in (0,1):raise RuntimeError('Docker 计算容器未就绪，请检查引擎和本地镜像')
    if p.returncode:raise ValueError('公式仅支持白名单变量、整数及四则运算，请检查除数')
    return p.stdout.decode().strip()

if __name__=='__main__':
    try:print(calculate(*json.loads(sys.stdin.buffer.read())))
    except Exception:sys.exit(1)
