"""A cream and petrol-blue rangefinder, brass lens rings, milled wheels, red shutter."""
from math import cos, sin, tau
import json
from pathlib import Path

palette = {
    "瓷白": {"color": "#FFEFCC", "finish": "satin"},
    "海蓝": {"color": "#236069", "finish": "matte"},
    "皮革": {"color": "#123D47", "finish": "matte"},
    "防滑条": {"color": "#245663", "finish": "satin"},
    "黑铬": {"color": "#222F39", "finish": "satin"},
    "消光黑": {"color": "#0C131D", "finish": "matte"},
    "石墨": {"color": "#46555D", "finish": "metal"},
    "滚花": {"color": "#364650", "finish": "satin"},
    "黄铜": {"color": "#E9AE59", "finish": "metal"},
    "香槟": {"color": "#FFD494", "finish": "metal"},
    "快门红": {"color": "#FC4A23", "finish": "gloss"},
    "内镜": {"color": "#214856", "finish": "gloss"},
    "镀膜": {"color": "#437781", "finish": "gloss"},
    "光圈": {"color": "#10202B", "finish": "gloss"},
    "蓝光": {"color": "#9BEBF4", "finish": "gloss", "glow": .27},
    "乳白": {"color": "#FFFCE7", "finish": "satin", "glow": .12},
}
objects = []
def group(name, p=(0,0,0), parent=objects):
    g = []
    parent.append(dict(name=name, type="group", pos=p, children=g))
    return g

def obj(parent, t, name, m, p, **kw):
    parent.append(dict(name=name, type=t, mat=m, pos=p, **kw))
def box(parent,name,m,p,size,fillet=0,**kw):
    obj(parent,"box",name,m,p,size=size,fillet=fillet,**kw)
def cyl(parent,name,m,p,r,h,f=0,front=False,segments=96):
    obj(parent,"cylinder",name,m,p,radius=r,height=h,fillet=f,segments=segments,rot=[0,90 if front else 0,0])
def ring(parent,name,m,p,r,i,h,f=.25,front=True):
    obj(parent,"tube",name,m,p,outer=r,inner=i,height=h,fillet=f,segments=128,rot=[0,90 if front else 0,0])
def glass(parent,name,m,p,x,y,d):
    obj(parent,"sphere",name,m,p,radius=1,scale=[x,y,d],segments=64)

body=group("01 · 机身")
box(body,"下包边","黑铬",(0,3.2,0),(128,6.4,40),3)
box(body,"底板","瓷白",(0,6,0),(132,9.5,42),4.4)
box(body,"下沿接缝","黄铜",(0,10.3,0),(130.6,1.6,41),.7)
box(body,"皮纹机身","海蓝",(0,37,0),(132,53.5,42),5)
box(body,"上沿接缝","黑铬",(0,62,0),(130,2.5,41),1)
box(body,"顶盖","瓷白",(0,72.3,0),(132,20.5,42),5.1)
box(body,"底部立足垫 A","消光黑",(-43,.75,1),(28,1.5,22),.7)
box(body,"底部立足垫 B","消光黑",(43,.75,1),(28,1.5,22),.7)
box(body,"后背盖","皮革",(0,37,20),(122,45,4),1.8)
box(body,"后背装饰","海蓝",(0,37,22),(106,36,2.5),1.2)
for side in (-1,1):
    hook=group("背带扣 "+str(side),(side*66,58,1),body)
    box(hook,"固定板","黄铜",(0,0,0),(3,12,10),1.4)
    ring(hook,"肩带环","香槟",(side*3.8,0,0),4.8,2.6,2.6,.8)
grip=group("02 · 防滑握把",(-49,36.6,-20))
box(grip,"弧形握把","皮革",(0,0,.1),(27,49,12),5.6)
for i in range(8):
    box(grip,f"握把纹 {i+1}","防滑条",(-8.75+2.5*i,0,-5.95),(1.24,39,1.18),.57)
front=group("03 · 取景和测光")
for name,x,width in [("取景框",43,27),("测距窗",7,14)]:
    box(front,name+"·压边","黄铜",(x,72.4,-21),(width,13,3.4),1.6)
    box(front,name+"·胶圈","消光黑",(x,72.4,-22.5),(width-2.4,10.9,2.4),1.15)
    box(front,name+"·镀膜","内镜",(x,72.4,-23.62),(width-5,8.4,1.3),.64)
    box(front,name+"·反光","镀膜",(x-.7,73.6,-24.26),(width-8,4.6,.21),.1)
    box(front,name+"·高光","蓝光",(x-1,75.35,-24.4),(width-10.2,.72,.22),.1)
box(front,"闪光窗座","黑铬",(-39,72.6,-21),(35,12.6,3.1),1.5)
box(front,"柔光罩","瓷白",(-39,72.6,-22.4),(32,10,2.6),1.2)
for i in range(13):
    box(front,f"导光栅 {i+1}","乳白",(-52.7+2.28*i,72.6,-23.74),(1.13,8.3,.65),.31)
cyl(front,"测光窗","黑铬",(-11,72.6,-21),4.4,2.4,.55,True)
cyl(front,"透镜","镀膜",(-11,72.6,-22.3),3,1.45,.55,True)
for i in range(3):
    box(front,f"饰线 {i}","香槟",(43,26+i*3,-21.24),(15-3*i,1.4,.9),.4)
cyl(front,"自拍键边框","黄铜",(43,49,-21),5.5,2.5,.55,True)
cyl(front,"自拍键","快门红",(43,49,-23),3.9,2.5,.75,True)

lens=group("04 · 镜筒与对焦",(0,36,-20))
cyl(lens,"固定卡口","黑铬",(0,0,-2),33,5,.9,True)
cyl(lens,"黄铜卡口","黄铜",(0,0,-5.5),31.8,3,.7,True)
cyl(lens,"镜筒","黑铬",(0,0,-14),30,17,1.2,True)
ring(lens,"细金边","香槟",(0,0,-9),30.4,28.7,1.1,.3)
milling=group("对焦环滚花",parent=lens)
for i in range(96):
    a = tau*i/96
    cyl(milling,f"直纹 {i+1:02d}","滚花",(29.85*cos(a),29.85*sin(a),-15.65),.68,10.2,.22,True,12)
ring(lens,"前压环","黄铜",(0,0,-22.5),30.5,26,3.5,.84)
ring(lens,"刻度盘","黑铬",(0,0,-24),28.9,22,2.5,.56)
ring(lens,"金色细线","香槟",(0,0,-25.2),28.2,27.64,.55,.14)
ring(lens,"透镜座","消光黑",(0,0,-25),22.45,19.7,3.5,.55)
ring(lens,"镜片内缘","石墨",(0,0,-26.7),20.95,19.55,.7,.22)
for i in range(36):
    a=tau*i/36
    cyl(lens,"光圈刻度 "+str(i+1),"快门红" if i==9 else "香槟",
        (25.3*cos(a),25.3*sin(a),-25.31),.92 if i==9 else (.55 if i%3==0 else .26),.2,.05,True,16)
glass(lens,"前镜片","内镜",(0,0,-24.4),19.8,19.8,3.5)
glass(lens,"内反射","镀膜",(0,0,-26),15,15,2.45)
glass(lens,"光阑","光圈",(0,0,-27),12.6,12.6,1.9)
glass(lens,"透光孔","消光黑",(0,0,-28),7.9,7.9,1)
glass(lens,"镜面亮斑","蓝光",(-6.1,6.6,-28.7),3.5,1.7,.28)
glass(lens,"镜面亮点","乳白",(-2.1,9.2,-28.5),.96,.96,.22)
glass(lens,"底面反光","镀膜",(5,-7.9,-28.7),2.75,.78,.22)

top=group("05 · 快门与拨盘")
for x,r,h in [(-44,12,6),(47,11,5.3)]:
    k=group("快门拨盘" if x<0 else "回卷拨盘",(x,82.5,0),top)
    cyl(k,"基座","黑铬",(0,.7,0),r+.55,2.1,.6)
    cyl(k,"主体","黄铜",(0,h/2+1,0),r,h,.88)
    for i in range(40):
        a=i*tau/40
        cyl(k,"滚纹 "+str(i+1),"香槟",((r-.12)*cos(a),h/2+1,(r-.12)*sin(a)),.46,h-1.4,.22,False,12)
    cyl(k,"顶面","黑铬",(0,h+1,0),r-1.5,1.45,.46)
    if x<0:
        cyl(k,"快门","快门红",(0,h+2.1,0),7,3.3,1.2)
    else:
        box(k,"卷片杆","黄铜",(0,h+2,0),(15,1.6,3.6),.76,rot=[-23,0,0])
box(top,"热靴底座","石墨",(2,83,2),(21,2.4,15),.8)
box(top,"热靴中槽","黑铬",(2,84.2,2),(16,1.4,14),.48)
for x in (-6,10):
    box(top,"触点轨道","香槟",(x,85,2),(3.2,2.4,15),.8)
spec=dict(name="TIDE · 海湾旁轴相机",unit="mm",materials=palette,objects=objects,
          notes="文字测试。奶油白拼孔雀蓝的复古旁轴相机，黄铜镜头圈、橙红快门和滚花拨轮。外观概念模型，未指定尺寸，机身宽度假设为 132 mm。",
          studio=dict(size=[1280,944],azimuth=24,elevation=19,lens=72,background="#DCE4DF",margin=.084,brightness=1.10))
Path(__file__).with_name("camera.json").write_text(json.dumps(spec,ensure_ascii=False,indent=2),encoding="utf-8")
