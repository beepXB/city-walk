#!/usr/bin/env python3
"""v0.1.201: озеро + мелководье + звук всплеска + меню выбора спавна."""
import xml.etree.ElementTree as ET, json, math, os, base64, re

PTS=[(56.220722,93.462702),(56.271711,93.462176),(56.271760,93.566022),(56.219501,93.572069)]
LAT0=min(p[0] for p in PTS); LAT1=max(p[0] for p in PTS)
LON0=min(p[1] for p in PTS); LON1=max(p[1] for p in PTS)
CLAT=(LAT0+LAT1)/2; CLON=(LON0+LON1)/2
R=6378137.0
def merc(lat,lon): return R*math.radians(lon), R*math.log(math.tan(math.pi/4+math.radians(lat)/2))
OX,OY=merc(CLAT,CLON)

nodes={}; ways=[]
for ev,el in ET.iterparse('/tmp/cw2/map/map.osm', events=('end',)):
    if el.tag=='node':
        try: nodes[el.get('id')]=(float(el.get('lat')),float(el.get('lon')))
        except: pass
        el.clear()
    elif el.tag=='way':
        nds=[n.get('ref') for n in el.findall('nd')]
        tags={t.get('k'):t.get('v') for t in el.findall('tag')}
        ways.append((el.get('id'),nds,tags)); el.clear()

def Pt(nd, margin=0.003):
    out=[]
    for n in nd:
        if n not in nodes: return None
        lat,lon=nodes[n]
        if not (LAT0-margin<=lat<=LAT1+margin and LON0-margin<=lon<=LON1+margin): return None
        x,y=merc(lat,lon)
        out.append(round((x-OX)*10)); out.append(round(-(y-OY)*10))   # минус: glTF переворачивает Y(север) в -Z
    return out
def closed(P): return P is not None and len(P)>=8 and P[0]==P[-2] and P[1]==P[-1]
def area_m2(P):
    a=0
    for i in range(0,len(P)-2,2): a+=P[i]*P[i+3]-P[i+2]*P[i+1]
    return abs(a)/2/100.0

BCAT={'apartments':0,'dormitory':1,'house':2,'detached':2,'terrace':2,'bungalow':2,'semidetached_house':2,
 'garages':3,'garage':3,'shed':3,'carport':3,
 'industrial':4,'warehouse':4,'service':4,'roof':4,'construction':4,'greenhouse':4,'hut':4,'sty':4,'barn':4,'factory':4,'manufacture':4,
 'school':5,'kindergarten':6,'hospital':7,'clinic':7,
 'retail':8,'commercial':8,'kiosk':8,'supermarket':8,'office':8,'shop':8,
 'civic':9,'university':9,'public':9,'government':9,'chapel':9,'train_station':9,'college':9,'museum':9,'theatre':9}
names=[]; nidx={}
def nm(s):
    if not s: return -1
    s=str(s).strip()
    if not s: return -1
    if s not in nidx: nidx[s]=len(names); names.append(s)
    return nidx[s]
B_=[];Rd=[];Ar=[];Fe=[];Ra=[];Wa=[]
HW={'motorway':0,'trunk':0,'primary':0,'primary_link':0,'secondary':1,'secondary_link':1,
    'tertiary':2,'tertiary_link':2,'residential':3,'unclassified':3,'living_street':3,'road':3,
    'service':4,'track':4,'services':4,'pedestrian':5,'footway':6,'path':7,'steps':8,'cycleway':9,'crossing':10}

for wid,nds,t in ways:
    isW = t.get('natural')=='water' or t.get('water') or t.get('landuse')=='reservoir'
    P = Pt(nds, 0.08 if isW else 0.003)     # воде даём широкий допуск — озеро выходит за bbox
    if not P or len(P)<4: continue
    bt=t.get('building')
    if bt:
        if not closed(P): continue
        poly=P[:-2]; A=area_m2(P)
        if A<25: continue
        cat=BCAT.get(bt)
        try: lv=int(float(t.get('building:levels',0)))
        except: lv=0
        if cat is None: cat = 0 if lv>=5 else (2 if lv>=1 else 10)
        if lv<=0: lv={0:5,1:5,2:2,3:1,4:2,5:3,6:2,7:4,8:2,9:3,10:1}.get(cat,2)
        if cat in (0,1) and lv<2: lv=2
        if cat==3 and lv>1: lv=1
        B_.append([cat, lv, nm(t.get('name') or t.get('addr:street')), poly]); continue
    hw=t.get('highway')
    if hw and hw in HW: Rd.append([HW[hw], nm(t.get('name')), P]); continue
    if t.get('railway') in ('rail','narrow_gauge','light_rail'): Ra.append(P); continue
    if t.get('barrier') in ('fence','wall','hedge','retaining_wall'):
        Fe.append([1 if t.get('barrier')=='wall' else 0, P]); continue
    if isW and closed(P):
        A=area_m2(P)
        if A>200000: Wa.append(P[:-2])
        continue
    le=t.get('leisure'); am=t.get('amenity'); lu=t.get('landuse')
    if le in ('pitch','stadium','sports_centre','track') and closed(P): Ar.append([1,P[:-2]]); continue
    if le=='playground' and closed(P): Ar.append([2,P[:-2]]); continue
    if am=='parking' and closed(P): Ar.append([0,P[:-2]]); continue
    if lu=='garages' and closed(P): Ar.append([3,P[:-2]]); continue

print('B',len(B_),'R',len(Rd),'A',len(Ar),'F',len(Fe),'T',len(Ra),'W',len(Wa),'names',len(names))
for i,P in enumerate(Wa):
    print('  lake',i,'ha',round(area_m2(P+[P[0],P[1]])/10000,1),'pts',len(P)//2)

# оставляем только самое большое озеро
if len(Wa) > 1:
    Wa.sort(key=lambda P: area_m2(P+[P[0],P[1]]), reverse=True)
    Wa = [Wa[0]]
CITY={'n':names,'b':B_,'r':Rd,'a':Ar,'f':Fe,'t':Ra,'w':Wa}
s=json.dumps(CITY,ensure_ascii=False,separators=(',',':'))
open('/home/user/CITY.json','w',encoding='utf-8').write(s)
print('CITY MB', round(len(s)/1e6,2))

# ---------- спавны ----------
import numpy as np
def world(nd):
    out=[]
    for n in nd:
        lat,lon=nodes[n]; x,y=merc(lat,lon)
        out.append(((x-OX)*0.55559,-(y-OY)*0.55559))
    return out
bc=[]
for wid,nds,t in ways:
    if 'building' in t and len(nds)>3: bc.append(world(nds))
bc=np.array([np.mean(p,axis=0) for p in bc])
targets={'old':['улица Ленина',None],'len':['улица 60 лет ВЛКСМ',None]}
for wid,nds,t in ways:
    n2=t.get('name','')
    for key in targets:
        tg=targets[key][0]
        if tg.lower() in n2.lower():
            pts=world(nds)
            for i in range(len(pts)-1):
                mx=(pts[i][0]+pts[i+1][0])/2; mz=(pts[i][1]+pts[i+1][1])/2
                d=int((np.hypot(bc[:,0]-mx,bc[:,1]-mz)<120).sum())
                cur=targets[key][1]
                if cur is None or d>cur[0]:
                    dx=pts[i+1][0]-pts[i][0]; dz=pts[i+1][1]-pts[i][1]
                    targets[key][1]=(d,mx,mz,math.atan2(-dx,-dz))
SP={}
for key in targets:
    v=targets[key][1]
    if v is None: print('MISS',key); continue
    SP[key]={'x':round(v[1],1),'z':round(v[2],1),'yaw':round(v[3],4),'dens':v[0]}
    print(key,targets[key][0],'dens',v[0],'at',SP[key]['x'],SP[key]['z'])
json.dump(SP,open('/home/user/spawns.json','w'),ensure_ascii=False)
print('DONE')
