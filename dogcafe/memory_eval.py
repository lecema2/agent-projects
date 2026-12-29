import json
from memory import retrieve
history=['直播退款扣减','搜索付费用户去重','重复订单多计','预算分配建议','净额原额差异','渠道排名对比',
         '广告点击转化','订单状态核账','活动销售额','优惠券核销','跨店购买','库存缺货']
cases=[('上次直播间退钱',1),('付费买家去重',2),('重复计入订单',3),('投放费用分配',4),
       ('净额差异',5),('渠道排行',6),('点击转化',7),('核账状态',8),('活动销售金额',9),
       ('优惠券',10),('跨店购买',11),('缺货库存',12),('天气预报',None),('物流时效',None)]
def dataset():
    return [dict(id=i,问题=q,口径='净额',销售分=78000,来源='长期') for i,q in reversed(list(enumerate(history,1)))]
def compare():
    rows=dataset()
    details=[]
    for q,target in cases:
        hits,stats=retrieve(rows,q)
        old=[r['id'] for r in rows[:5]]
        new=[r['id'] for r in hits['长期']]
        details.append(dict(query=q,target=target,baseline=old,retrieval=new))
    return details
if __name__=='__main__':
    print(json.dumps(compare(),ensure_ascii=False,indent=2))
