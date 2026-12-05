"""Nine dimensioned axonometric study solids. Coordinates are in millimetres."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
from math import cos, sin, tan, radians, sqrt, isclose
import cadquery as cq
from ch56_projection import profile
from OCP.BRepAdaptor import BRepAdaptor_Surface

def box(x0,x1,y0,y1,z0,z1):
    return cq.Solid.makeBox(x1-x0,y1-y0,z1-z0,(x0,y0,z0))

def cyl(r,z0,z1,x=0,y=0):
    return cq.Solid.makeCylinder(r,z1-z0,(x,y,z0))

def bore(r,start,end,axis):
    return cq.Solid.makeCylinder(r,end, start, axis)

def web(yz,width,x=0):
    return profile('YZ',x-width/2,width,yz)

def merge(*parts):
    result=parts[0]
    for part in parts[1:]:result=result.fuse(part)
    return result.clean()

def round_ends(r,a,b,z0,z1):
    return merge(box(-r,r,a,b,z0,z1),cyl(r,z0,z1,y=a),cyl(r,z0,z1,y=b))

def dovetail(width,height,length):
    half=width/2
    flare=height/tan(radians(60))
    return profile('XZ',-length-1,2*length+2,[[-half,-.01],[half,-.01],[half+flare,height],[-half-flare,height]])

def upper_tangent(start,center,radius):
    dy,dz=start[0]-center[0],start[1]-center[1]
    squared=dy*dy+dz*dz;normal=radius*sqrt(squared-radius*radius)
    return (center[0]+(radius*radius*dy+normal*dz)/squared,
            center[1]+(radius*radius*dz-normal*dy)/squared)


class Study:
    def __init__(self, key,title, assumptions):
        self.key=key;self.title=title;self.assumptions=assumptions;self.dimensions=[];self.probes=[]
    def span(self,name,view,axis,a,b,category='定形',basis='取该特征两端的平面、边或轴线'):
        value=abs(b[axis]-a[axis])
        self.dimensions.append(dict(feature=name,category=category,view=view,axis=axis,a=a,b=b,label=f'{value:g}',value=value,basis=basis))
    def radial(self,name,view,center,r,quantity=1,radius=False):
        a=[center[0]+.8*r,center[1]+.6*r];value=r if radius else 2*r
        self.dimensions.append(dict(feature=name,category='定形',view=view,a=a,axis=None,value=value,
                                    label=(f'{quantity}×' if quantity>1 else '')+('R' if radius else 'Ø')+f'{value:g}',
                                    basis='取圆弧圆心与弧上点' if radius else '在垂直于圆柱轴线的视图取真圆',radius=r))
    def angle(self,name,view,a,b,baseline):
        import math
        value=round(math.degrees(math.atan2(abs(b[1]-a[1]),abs(b[0]-a[0]))),6)
        self.dimensions.append(dict(feature=name,category='定形',view=view,a=a,b=b,baseline=baseline,axis=None,value=value,
                                    label=f'{value:g}°',basis='取燕尾槽斜边与水平底边的锐角'))
    def finish(self,shape,probes):
        self.shape=shape.clean();self.probes=probes
        if not self.shape.isValid() or len(self.shape.Solids())!=1:raise ValueError(self.key+' 未形成单一有效实体')
        self.checks=[]
        for point,material in probes:
            passing=self.shape.isInside(cq.Vector(*point),1e-6)==material
            if not passing:raise ValueError((self.key,point,material))
            self.checks.append(dict(name='材料探针 '+str(point),expected='材料' if material else '空',measured='材料' if material else '空',passed=True))
        surfaces=[(f,BRepAdaptor_Surface(f.wrapped).Cylinder()) for f in self.shape.Faces() if f.geomType()=='CYLINDER']
        for d in self.dimensions:
            if 'radius' in d:
                j={'top':2,'front':1,'left':0}[d['view']]
                if not any(isclose(c.Radius(),d['radius'],abs_tol=1e-5) and abs(c.Axis().Direction().Coord()[j])>.999 for f,c in surfaces):
                    raise ValueError((self.key,d['feature'],'缺同向圆柱面'))
        return self

def stepped_clamp():
    s=Study('fork-clamp','双耳阶梯夹座','按两耳同轴对称布置；200 取两安装耳孔心距。上板两切角按长 32、退进 20 对称处理；背壁上缘按 20×32 斜面重建。上下夹口的 Ø32 按共轴处理。')
    base=merge(round_ends(42,-100,100,0,32),box(-72,72,-53,53,0,48))
    for y in (-100,100):base=base.cut(cyl(21,-1,34,y=y))
    wall=box(-72,-27,-53,53,48,126)
    upper=profile('XY',94,32,[[-72,-53],[40,-53],[72,-33],[72,33],[40,53],[-72,53]])
    bevel=profile('XZ',-54,108,[[-73,92.4],[-52,126],[-52,128],[-73,128]])
    solid=merge(base,wall,upper).cut(bevel).cut(cyl(16,-1,128,27,-13)).cut(cyl(27,116,128,27,-13))
    s.radial('安装耳孔组','top',(0,-100),21,2);s.radial('安装耳外圆弧','top',(0,-100),42,radius=True)
    s.radial('上板沉孔','top',(27,-13),27);s.radial('同轴通孔','top',(27,-13),16)
    s.span('沉孔深度','front',1,(27,116),(27,126));s.span('安装耳厚','front',1,(0,0),(0,32));s.span('夹座底台高','front',1,(65,0),(65,48))
    s.span('上板厚','front',1,(50,94),(50,126));s.span('立壁宽','front',0,(-72,70),(-27,70));s.span('夹座总高','front',1,(-72,0),(-72,126),'总体')
    s.span('中部台长','top',1,(-72,-53),(-72,53));s.span('上下板宽','top',0,(-72,0),(72,0),'总体')
    s.span('孔心至后缘','top',1,(27,-13),(27,53),'定位');s.span('耳边至台侧','top',0,(42,55),(72,53),'定位');s.span('上板切角横向长','top',0,(40,53),(72,33));s.span('上板切角退进','top',1,(40,53),(72,33));s.span('背壁斜面进深','front',0,(-72,94),(-52,126));s.span('两耳孔心距','top',1,(0,-100),(0,100),'定位');s.span('孔轴距侧基准','top',0,(27,0),(72,0),'定位')
    return s.finish(solid,[((0,-100,16),False),((27,0,100),False),((51,-13,121),False),((49,0,100),True),((-55,0,75),True),((0,0,70),False)])

def stepped_boss():
    s=Study('stepped-boss','双孔阶梯凸台与燕尾槽','两个孔轴按底板宽度对称，22 为前端到首孔轴距离。燕尾槽沿底板纵向贯通，侧缺口位于来图可见一侧。')
    base=box(-22,22,0,68,0,15).cut(dovetail(22,9,70)).cut(box(19,23,16,24,-1,16))
    top=round_ends(14,22,46,15,30)
    raised=round_ends(14,22,46,30,38).intersect(box(-15,15,34,65,29,39))
    sh=merge(base,top,raised)
    for y in (22,46):sh=sh.cut(cyl(8,-1,40,y=y))
    s.radial('两安装通孔','top',(0,22),8,2);s.radial('凸台两端圆弧','top',(0,46),14,radius=True)
    s.span('前端至孔轴','top',1,(0,0),(0,22),'定位');s.span('孔距','top',1,(0,22),(0,46),'定位')
    s.span('高阶前沿定位','top',1,(0,22),(0,34),'定位');s.span('台阶高差','left',1,(-34,30),(-34,38))
    s.span('基座长','top',1,(22,0),(22,68),'总体');s.span('基座宽','front',0,(-22,0),(22,0),'总体');s.span('基座厚','front',1,(22,0),(22,15));s.span('总高','front',1,(14,0),(14,38),'总体')
    s.span('侧缺口起点','top',1,(22,0),(22,16),'定位');s.span('侧缺口宽','top',1,(19,16),(19,24));s.span('侧缺口深','top',0,(19,20),(22,20))
    s.span('燕尾槽口宽','front',0,(-11,0),(11,0));s.span('燕尾槽深','front',1,(11,0),(11,9))
    s.angle('燕尾槽侧角','front',(11,0),(11+9/sqrt(3),9),(-1,0))
    return s.finish(sh,[((0,22,25),False),((10,46,35),True),((10,22,35),False),((0,10,5),False),((20.5,20,12),False)])

def bent_arm():
    s=Study('curved-arm','圆弧悬臂与沉孔底板','底板前后方向取 60，圆角 R15。38 取支承底面至上端圆台底面的高度；上孔按贯通悬臂处理。')
    base=cq.Workplane('XY').box(100,60,15,centered=(True,True,False)).edges('|Z and <Y').fillet(15).val()
    by=-8
    for x in (-25,25):base=base.cut(cyl(7.5,-1,16,x,by)).cut(cyl(13,12,16,x,by))
    # Both quarter-circles have the same tangent center and join the vertical and horizontal legs.
    q=1/sqrt(2);outer=24;inner=10;cy=40;cz=38
    arm=web([(16,15),(30,15),(30,cz),['arc',(cy-inner*q,cz+inner*q),(cy,cz+inner)],(75,48),(75,62),(40,62),['arc',(cy-outer*q,cz+outer*q),(16,cz)]],50)
    tangent=upper_tangent((-30,15),(cy,cz),outer)
    rib=web([(-30,15),(tangent[0],15),tangent],9)
    sh=merge(base,arm,rib,cyl(25,38,72,y=75)).cut(cyl(12,37,74,y=75))
    s.radial('端部圆台','top',(0,75),25);s.radial('悬臂端孔','top',(0,75),12)
    s.radial('底板通孔组','top',(-25,by),7.5,2);s.radial('底板沉孔口','top',(25,by),13,2)
    s.radial('底板圆角','top',(-35,-15),15,radius=True);s.radial('弯臂外圆弧','left',(-40,38),24,radius=True);s.radial('弯臂内圆弧','left',(-40,38),10,radius=True)
    s.span('沉孔深度','front',1,(25,12),(25,15));s.span('加强筋厚','top',0,(-4.5,-10),(4.5,-10));s.span('弯臂壁厚','left',0,(-30,40),(-16,40));s.span('端台凸出高度','left',1,(-75,62),(-75,72))
    s.span('底板厚','front',1,(50,0),(50,15));s.span('端台总厚','left',1,(-75,38),(-75,72));s.span('端台底部定位','left',1,(-30,0),(-75,38),'定位');s.span('后缘至端孔轴','top',1,(0,30),(0,75),'定位')
    s.span('底孔轴距','top',0,(-25,by),(25,by),'定位');s.span('底孔轴距后缘','top',1,(25,by),(25,30),'定位')
    s.span('底板宽','top',0,(-50,0),(50,0),'总体');s.span('底板深','top',1,(50,-30),(50,30),'总体')
    return s.finish(sh,[((25,-8,9),False),((35,-8,14),False),((35,-8,9),True),((0,75,70),False),((0,20,33),True),((12,0,27),False)])

def slotted_lug():
    s=Study('slotted-lug','燕尾底座与长圆孔耳板','圆头耳板靠底座一侧，中心槽贯穿耳板；耳板比 8 厚肋向内凸出 4。槽两圆心高差按 5，槽下圆心距耳板安装面按 8。阶面过渡位置由来图比例估计。')
    base=merge(box(-15,15,0,32,0,12),box(-15,15,32,56,0,8)).cut(dovetail(12,5,60))
    cy=44;low=16;high=21
    ear=web([(32,8),(56,8),(56,high),['arc',(cy,high+12),(32,high)]],12,-9)
    tangent=upper_tangent((0,20),(cy,high),12)
    rib=web([(0,12),(0,20),tangent,(tangent[0],8),(32,8),(32,12)],8,-11)
    cut=web([(cy-6,low),['arc',(cy,low-6),(cy+6,low)],(cy+6,high),['arc',(cy,high+6),(cy-6,high)]],40)
    sh=merge(base,ear,rib).cut(cut)
    s.radial('耳板圆头','left',(-cy,high),12,radius=True);s.radial('槽端圆弧','left',(-cy,high),6,radius=True)
    s.span('槽上下圆心距','left',1,(-cy,low),(-cy,high),'定位');s.span('下槽心相对安装面高度','left',1,(-cy,8),(-cy,low),'定位')
    s.span('耳板超出肋侧面','top',0,(-7,cy),(-3,cy),'定位');s.span('斜肋厚','top',0,(-15,10),(-7,10))
    s.span('前端肋顶高','front',1,(-15,0),(-15,20));s.span('前部台厚','front',1,(15,0),(15,12));s.span('后部台厚','left',1,(-56,0),(-56,8))
    s.span('燕尾槽口','front',0,(-6,0),(6,0));s.span('燕尾槽深','front',1,(6,0),(6,5));s.angle('燕尾槽角','front',(6,0),(6+5/sqrt(3),5),(-1,0))
    s.span('底座总长','top',1,(15,0),(15,56),'总体');s.span('底座总宽','front',0,(-15,0),(15,0),'总体')
    return s.finish(sh,[((-13,44,17),False),((-13,44,30),True),((10,45,7),True),((10,45,10),False),((0,1,3),False)])

def pipe_lug():
    s=Study('pipe-lug','横接管与后耳板','侧向小孔按与竖直大孔连通；板跨距 46 按主套轴线至耳板前面重建，后缘多出 8。')
    base=merge(box(-17.5,17.5,0,62,13,22),cyl(17.5,0,35))
    ear=profile('XZ',46,8,[[-17.5,22],[17.5,22],[17.5,42],['arc',[0,59.5],[-17.5,42]]])
    sh=merge(base,ear,bore(10,(0,-24,18),24,(0,1,0))).cut(cyl(13.5,-1,36)).cut(bore(7,(0,-25,18),26,(0,1,0))).cut(bore(9,(0,45,42),10,(0,1,0)))
    s.radial('主套外径','top',(0,0),17.5);s.radial('主套内孔','top',(0,0),13.5);s.radial('耳孔','front',(0,42),9)
    s.radial('后耳外弧','front',(0,42),17.5,radius=True);s.radial('前管外径','front',(0,18),10);s.radial('前管内孔','front',(0,18),7)
    s.span('前管伸至端面','top',1,(0,-24),(0,0),'定位');s.span('横管轴高','front',1,(0,0),(0,18),'定位')
    s.span('耳板前面位置','top',1,(0,0),(0,46),'定位');s.span('后耳孔轴高','front',1,(0,22),(0,42),'定位')
    s.span('连接板厚','left',1,(-62,13),(-62,22));s.span('板底相对套底高','front',1,(0,0),(0,13),'定位')
    s.span('主套总高','front',1,(17.5,0),(17.5,35),'总体');s.span('耳板厚','top',1,(10,46),(10,54));s.span('板后缘余量','top',1,(10,54),(10,62),'定位')
    return s.finish(sh,[((0,0,16),False),((0,-20,18),False),((8,-20,18),True),((0,50,42),False),((13,50,42),True)])

def saddle():
    s=Study('stepped-saddle','阶梯半圆鞍座与轴孔','前方沿轴向观察同轴阶梯。Ø38/Ø20 完整环段取宽 20，R19 与 R27 开口段按全宽 50、外段宽 15 分配；端耳关于中面对称。')
    base=web([(-50,0),(50,0),(50,5),(35,40),(-35,40),(-50,5)],50)
    axis=(1,0,0)
    base=base.cut(bore(19,(-5,0,40),15,axis)).cut(bore(27,(10,0,40),16,axis))
    sh=merge(base,bore(19,(-25,0,40),20,axis),round_ends(12,-60,60,0,10)).cut(bore(10,(-26,0,40),22,axis))
    for y in (-60,60):sh=sh.cut(cyl(7,-1,12,y=y))
    s.radial('完整轴环外径','left',(0,40),19);s.radial('轴环通孔','left',(0,40),10);s.radial('中间鞍槽','left',(0,40),19,radius=True);s.radial('大鞍槽','left',(0,40),27,radius=True)
    s.radial('安装孔组','top',(0,-60),7,2);s.radial('安装耳端圆弧','top',(0,-60),12,radius=True)
    s.span('安装孔轴距','top',1,(0,-60),(0,60),'定位');s.span('完整轴环宽','top',0,(-25,0),(-5,0));s.span('外侧鞍槽宽','top',0,(10,0),(25,0))
    s.span('轴线相对底面高','left',1,(0,0),(0,40),'定位');s.span('端部斜面起点高','left',1,(50,0),(50,5))
    s.span('安装耳厚','left',1,(60,0),(60,10));s.span('鞍座顶部长度','left',0,(-35,40),(35,40));s.span('鞍座底长','left',0,(-50,0),(50,0),'总体');s.span('鞍座宽','front',0,(-25,0),(25,0),'总体')
    return s.finish(sh,[((-15,0,40),False),((-15,0,55),True),((18,0,24),False),((0,0,18),True),((0,60,4),False)])

def fork_ring():
    s=Study('fork-ring','半圆叉口与带筋套筒','R48 与 R36 分别取可见叉口外、内弧。R56 取连接板下方的同心退让界线。侧孔按从右侧钻穿近侧套壁、与竖孔连通处理；孔心距顶面 17，筋厚 11。叉口端面距过叉心的横向基准线 5。')
    fork=cyl(48,4,17).cut(cyl(36,-1,18)).intersect(box(-60,60,5,55,-1,18))
    # The lower relief is trimmed by the bridge and the fork.
    bridge=box(-26,26,5,108,0,13).cut(cyl(36,-1,20)).cut(cyl(56,-1,4))
    tube=cyl(26,0,52,y=108)
    contact=108-sqrt(26**2-5.5**2)
    rib=web([(58,13),(86,13),(86,13+31*(86-58)/(contact-58))],11)
    sh=merge(fork,bridge,tube,rib).cut(cyl(16,-1,54,y=108)).cut(bore(9,(0,108,35),28,(1,0,0)))
    s.radial('套筒外径','top',(0,108),26);s.radial('套筒通孔','top',(0,108),16);s.radial('侧孔','left',(-108,35),9)
    s.radial('半圆叉内弧','top',(0,0),36,radius=True);s.radial('半圆叉外弧','top',(0,0),48,radius=True);s.radial('板下退让弧','top',(0,0),56,radius=True)
    s.span('叉端距圆心基准','top',1,(0,0),(43,5),'定位');s.span('筋宽','top',0,(-5.5,65),(5.5,65));s.span('筋前缘到套轴','top',1,(0,58),(0,108),'定位');s.span('筋顶高于板面','left',1,(-contact,13),(-contact,44))
    s.span('叉顶距支承面','front',1,(40,0),(40,17));s.span('连接板厚','left',1,(-65,0),(-65,13));s.span('叉端底面退让','left',1,(-40,0),(-40,4),'定位')
    s.span('侧孔至套顶','left',1,(-108,35),(-108,52),'定位');s.span('两圆心距','top',1,(0,0),(0,108),'定位');s.span('总高','front',1,(26,0),(26,52),'总体')
    return s.finish(sh,[((0,108,20),False),((22,108,35),False),((22,108,20),True),((0,40,12),True),((0,40,2),False),((0,60,2),True),((0,47,16),True),((0,49,16),False),((0,19,12),False),((0,75,22),True)])

def ring_platform():
    s=Study('overhung-ring','双耳底板与悬臂圆台','180 取两底孔中心距；80 取长圆底板宽度。166 从底板前缘量至端部大孔轴线。立板后面与底板后缘平齐。上板和立板的贴合面按无间隙重建。')
    base=merge(box(-90,90,-40,40,0,28),cyl(40,0,28,x=-90),cyl(40,0,28,x=90))
    for x in (-90,90):base=base.cut(cyl(18,-1,30,x=x))
    deck_front=12;cy=126
    wall=box(-54,54,12,40,28,86)
    deck=merge(box(-54,54,deck_front,cy,56,86),cyl(54,56,86,y=cy))
    rib=web([(-40,28),(12,28),(12,86)],30)
    sh=merge(base,wall,deck,rib,cyl(54,86,106,y=cy)).cut(cyl(34,55,108,y=cy))
    s.radial('端部圆台','top',(0,cy),54);s.radial('大端通孔','top',(0,cy),34);s.radial('安装孔组','top',(-90,0),18,2)
    s.span('孔心距','top',0,(-90,0),(90,0),'定位');s.span('底板深','top',1,(-90,-40),(-90,40));s.span('底板厚','front',1,(90,0),(90,28))
    s.span('肋厚','top',0,(-15,-25),(15,-25));s.span('立壁厚','top',1,(30,12),(30,40));s.span('上板宽','front',0,(-54,70),(54,70))
    s.span('上板厚','left',1,(-100,56),(-100,86));s.span('圆台凸出高度','left',1,(-126,86),(-126,106));s.span('大孔轴位置','top',1,(0,-40),(0,126),'定位');s.span('支承至端台顶','front',1,(54,0),(54,106),'总体')
    return s.finish(sh,[((90,0,15),False),((0,126,70),False),((45,126,94),True),((0,-15,40),True),((30,100,70),True),((30,100,40),False)])

def notched_ring():
    s=Study('notched-ring','开槽套筒与小端孔','54 取两竖孔轴距，40 为支承底面至套顶。两个槽唇同高，横槽宽 12；直壁段深 8、底圆弧 R6。肋顶与主套外壁相接。')
    a,b,spacing=12,22.5,54
    k=(b-a)/spacing;u=sqrt(1-k*k)
    base=merge(cyl(a,0,9),cyl(b,0,9,y=spacing),profile('XY',0,9,[[-a*u,-a*k],[a*u,-a*k],[b*u,spacing-b*k],[-b*u,spacing-b*k]]))
    contact=spacing-sqrt(b*b-4.5**2);toe=contact-15
    sh=merge(base,cyl(a,9,15),cyl(b,9,40,y=spacing),web([(toe,9),(35,9),(35,9+20*(35-toe)/15)],9))
    sh=sh.cut(cyl(6,-1,17)).cut(cyl(12,-1,51,y=spacing))
    sh=sh.cut(box(-24,24,48,60,32,42)).cut(bore(6,(-24,54,32),48,(1,0,0)))
    s.radial('小端外径','top',(0,0),12);s.radial('小端通孔','top',(0,0),6);s.radial('主套外径','top',(0,54),22.5);s.radial('主套通孔','top',(0,54),12);s.radial('横槽底圆弧','left',(-54,32),6,radius=True)
    s.span('连接板厚','front',1,(0,0),(0,9));s.span('小端总高','front',1,(0,0),(0,15));s.span('筋板厚','top',0,(-4.5,25),(4.5,25))
    s.span('筋脚长度','top',1,(4.5,toe),(4.5,contact));s.span('筋与套壁处高','left',1,(-contact,9),(-contact,29))
    s.span('横槽宽','left',0,(-60,32),(-48,32));s.span('槽直壁深','left',1,(-54,32),(-54,40))
    s.span('两端孔心距','top',1,(0,0),(0,54),'定位');s.span('主套总高','left',1,(-54,0),(-54,40),'总体')
    return s.finish(sh,[((0,0,10),False),((0,54,28),False),((18,54,30),False),((18,54,24),True),((0,35,39),True),((0,72,39),True),((0,25,16),True)])

STUDIES=(stepped_clamp,stepped_boss,bent_arm,slotted_lug,pipe_lug,saddle,fork_ring,ring_platform,notched_ring)
