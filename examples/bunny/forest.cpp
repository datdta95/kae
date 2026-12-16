// Orthographic preview renderer. Y is up. Larger Z is nearer to the camera.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>
using namespace std;
constexpr int W=1280,H=720;
constexpr float pi=3.14159265f;
struct RGB {unsigned char r,g,b;};
static_assert(sizeof(RGB)==3);
RGB pic[H][W]; float depth[H][W];
float T,S=120,cx=0,cy=3,night=0;
int scene;
float clamp1(float a){return clamp(a,0.f,1.f);}
float ease(float a,float b,float t){float v=clamp1((t-a)/(b-a));return v*v*(3-2*v);}
float step(float a,float b){return ease(a,b,T);}
int mix(int a,int b,float v){
 int c=0;for(int i=0;i<24;i+=8)c|=int(((a>>i)&255)*(1-v)+((b>>i)&255)*v)<<i;return c;
}
int X(float x){return roundf((x-cx)*S+W*.5f);}
int Y(float y){return roundf((cy-y)*S+H*.5f);}
unsigned char col(float x){return (unsigned char)min(255.f,max(0.f,x));}
RGB rgb(int c,float l=1,float h=0){return {col((c>>16)*l+h),col(((c>>8)&255)*l+h),col((c&255)*l+h)};}
void ball(float x,float y,float z,float a,float b,float d,int color,float angle=0,float light=1){
 float co=cosf(angle),si=sinf(angle);
 float r=S*sqrtf(a*a*co*co+b*b*si*si),s=S*sqrtf(a*a*si*si+b*b*co*co);
 float px=(x-cx)*S+W*.5f,py=(cy-y)*S+H*.5f;
 int xl=max(0,int(px-r)),xr=min(W-1,int(px+r)),yt=max(0,int(py-s)),yb=min(H-1,int(py+s));
 if(xr<xl||yb<yt)return;
 float du=co/(S*a),dv=-si/(S*b);
 for(int j=yt;j<=yb;j++){
  float u=((xl-px)*co+(py-j)*si)/(S*a),v=(-(xl-px)*si+(py-j)*co)/(S*b);
  for(int i=xl;i<=xr;i++,u+=du,v+=dv){
   float k=1-u*u-v*v;if(k<=0)continue;
   float nz=sqrtf(k),pz=z+d*nz;if(pz<depth[j][i])continue;
   depth[j][i]=pz;
   float nx=u*co-v*si,ny=u*si+v*co;
   float lit=.78f+.28f*ny-.15f*nx+.38f*nz;
   float rim=1-nz;rim*=rim;
   float l=(.59f+.415f*lit)*light;
   float spec=max(0.f,-.31f*nx+.44f*ny+.843f*nz);
   spec*=spec;spec*=spec;spec*=spec;spec*=spec;
   pic[j][i]=rgb(color,l,12*spec+22*rim);
  }
 }
}
void halo(float x,float y,float r,int c,float amount){
 int u=X(x),v=Y(y);float rr=S*r;
 for(int j=max(0,int(v-rr));j<=min(H-1,int(v+rr));j++)
 for(int i=max(0,int(u-rr));i<=min(W-1,int(u+rr));i++){
  float k=1-((i-u)*(i-u)+(j-v)*(j-v))/(rr*rr);if(k<=0)continue;
  k=k*k*k*amount;auto &p=pic[j][i];p={col(p.r+(int(c>>16)-p.r)*k),col(p.g+(((c>>8)&255)-p.g)*k),col(p.b+((c&255)-p.b)*k)};
 }
}
void groundShadow(float x,float y,float a){
 ball(x,y,-1,a,.113,.01,mix(0x739642,0x263260,night),0,.84);
}
void tree(float x,float y,float k,int id){
 int bark=mix(0x9e5739,0x433055,night);
 ball(x,y+1.52*k,-4,.35*k,1.98*k,.2,bark,.025);
 ball(x-.32*k,y+2.23*k,-4,.15*k,1.01*k,.18,bark,.62);
 ball(x+.41*k,y+2.46*k,-4,.17*k,1.17*k,.16,bark,-.68);
 for(int j=0;j<8;j++){
  float a=j*2.4f;int c=j%3==0?0x57b456:j%3==1?0x86cc52:0x318e61;
  ball(x+cosf(a)*.94*k,y+(3.73f+.75f*sinf(a))*k,-3.7+j*.12,.92*k,.94*k,.22*k,mix(c,0x264778+id*2,night));
 }
}
void flower(float x,float y,float k,int i){
 float a=.18f*sinf(T*1.93f+i*1.71f);float u=x+.36f*k*sinf(a),v=y+.38*k;
 ball(x+.18*k*sinf(a),y+.18*k,-.72,.028*k,.23*k,.015,0x297456,-a);
 ball(x-.07*k,y+.11*k,-.68,.14*k,.055*k,.021,0x3e9755,-.53);
 int c=i%3==0?0xff809b:i%3==1?0xfff1c9:0xb9a1ff;
 for(int j=0;j<5;j++){
  float theta=2*pi*j/5+a;
  ball(u+.101*k*cosf(theta),v+.101*k*sinf(theta),-.62,.104*k,.072*k,.032,mix(c,0x8783ba,night*.57),theta);
 }
 ball(u,v,-.53,.079*k,.079*k,.04,0xffbd23);
}
void sky(float scroll){
 float dusk=step(150,174),dark=step(183,215);night=dark;
 int top=mix(mix(0x62c8fb,0x915db8,dusk),0x10194c,dark);
 int bottom=mix(mix(0xfff6cc,0xffb772,dusk),0x6363ae,dark);
 for(int j=0;j<H;j++){
  float y=cy+(H*.5-j)/S;
  RGB color=rgb(mix(top,bottom,clamp1((6.8f-y)/5.6f)));
  fill_n(pic[j],W,color);fill_n(depth[j],W,-1000.f);
 }
 if(dark<.98){
  float sy=5.18-3.6*step(157,211);
  halo(1.38,sy,1.65,0xffe56d,.63);
  ball(1.38,sy,-18,.54,.54,.15,0xffe677);
  for(int i=0;i<4;i++){
   float x=-6+i*4.2f+fmodf(T*.026f,3.f),y=4.25+.44*sinf(2.6*i);
   for(int j=-1;j<=1;j++)ball(x+.48*j,y-.12*abs(j),-16,.64,.23+.2*(j==0),.07,mix(0xfff9eb,0xc9a2cb,dusk));
  }
 }
 if(dark>0){
  for(int i=0;i<92;i++){
   float x=-6+((i*113)%239)*.05,y=2.2+((i*173)%149)*.029;
   float r=.015+.013*(1+sinf(1.85*T+i*8));
   int color=mix(0x49498c,0xffefad,dark);
   ball(x,y,-13,r,r,.01,color);
   if(i%6==0){ball(x,y,-12,.009,r*2.5,.01,color);ball(x,y,-12,r*2,.01,.01,color);}
  }
  ball(-4.06,4.94,-11,.47,.47,.13,0xfff0cc);
  for(int i=0;i<3;i++)ball(-4.18+.13*i,5.1-.17*i,-10.8,.068,.062,.01,0xf4d697);
 }
 for(int i=-3;i<5;i++){
  float x=i*2.5f-fmodf(scroll*.18f,2.5f);
  ball(x,.35,-9,3.3,1.92+.34*sinf(i*2),.32,mix(0x66be8a,0x384984,night));
  ball(x+.86,-.03,-7,2.38,1.91+.42*cosf(2*i),.2,mix(0xa5d653,0x2c637a,night));
 }
 if(scene<=3){
  for(int i=-2;i<=4;i++){
   float x=i*4.35f-3.85f-scroll*.38f;
   tree(x,1.33,.93+.19*cosf(i*3),i);
  }
 }else if(scene==4)tree(3.77,1.25,1.24,1);
 float slope=scene==4?.075*(1-step(183,193)):0;
 for(int j=0;j<H;j++){
  float y=cy+(H*.5-j)/S;if(y>2.25)continue;
  for(int i=0;i<W;i++){
   float x=cx+(i-W*.5f)/S,gy=y-slope*x+.029*x*x;
   if(gy>1.54)continue;
   int c=mix(0xc7e653,0x6bb944,clamp1(1.43f-gy));
   if(gy>.45&&gy<.99&&scene<=4)c=mix(0xffdc91,0xe6ad60,clamp1(.98-gy));
   pic[j][i]=rgb(mix(c,0x275578,night*.87));depth[j][i]=-2;
  }
 }
 for(int i=0;i<24;i++){
  float x=-6.7+fmodf(i*2.513f+130-scroll,13.4f);
  float y=(i%2?1.16:.06)+.078*sinf(i*1.7)+x*slope;
  flower(x,y,i%2?.59:.95,i);
 }
}
constexpr int ink=0x3d2633;
void smile(float x,float y,float z,float k,float voice,float mood){
 for(int i=-9;i<=9;i++){
  float t=i/9.f;
  ball(x+.165*k*t,y+.071*k*t*t*mood,z,.025*k,.024*k,.009,ink);
 }
 if(voice>.035){
  ball(x,y-.053*voice*k+.033*k,z+.018,(.135+.046*voice)*k,(.03+.12*voice)*k,.016,ink);
  ball(x,y-.105*voice*k+.019*k,z+.036,.083*k,.047*voice*k,.006,0xff8789);
 }
}
void eyes(float x,float y,float z,float k,float dx,float dy,float blink,float mood){
 for(int s:{-1,1}){
  float u=x+s*.31*k,v=y;
  float open=1-.95f*blink;
  ball(u,v,z,.109*k,.15*k*open,.046*k,0x482c32);
  if(open>.25){
   ball(u+.027*k*dx,v+.031*k*dy,z+.043*k,.076*k,.098*k*open,.023*k,0x291d30);
   ball(u+(.026*dx-.027)*k,v+(.055+.02*dy)*k*open,z+.07*k,.032*k,.037*k*open,.009,0xfffcff);
   ball(u+.037*k,v-.034*k*open,z+.066*k,.014*k,.014*k*open,.006,0xfff6e1);
  }
  ball(x+s*.454*k,y-.184*k,z-.006*k,.123*k,.057*k,.017*k,0xff9995);
  if(mood<0)ball(u,v+.216*k,z,.105*k,.019*k,.012,ink,-s*.39);
 }
}
void friend3d(bool bear,float x,float floorY,float lift,float walk,float gazeX,float gazeY,float voice,float wave,float sit,float apple,float reach){
 float p=bear?1.8:0;
 float breath=.024*sinf(2.37*T+p);
 float y=floorY+lift-.17*sit;
 float direction=bear?-1:1;
 int fur=bear?0xc47742:0xfff8eb,inner=bear?0x8c4535:0xffa2af;
 int shirt=bear?0x239999:0xee5868;
 float sw=walk*sinf(9*T+p);
 float z=1;
 float h=y+(bear?1.88:1.71)+breath;
 float faceX=x+.061*gazeX;
 float blink=powf(max(0.f,cosf(1.77*T+p)),110);
 groundShadow(x,floorY,.68-.17*lift);
 if(!bear){
  ball(x-.53,y+.47,z-.19,.235,.228,.2,0xfff8ec);
  for(int s:{-1,1}){
   float angle=-s*(.174+.13*lift+.052*sinf(2.91*T+s))-.09*sw;
   float ex=x+s*.317-.55*sinf(angle);
   ball(ex,h+.976,z,.211,.706,.156,fur,angle);
   ball(ex,h+1.013,z+.145,.112,.525,.04,inner,angle);
  }
 }else{
  for(int s:{-1,1}){
   ball(x+s*.637,h+.505,z,.338,.342,.214,fur);
   ball(x+s*.637,h+.505,z+.19,.209,.201,.071,inner);
  }
 }
 ball(x,y+.737+breath,z,.588+.13*bear,.703,.48,shirt);
 ball(x,y+.733+breath,z+.459,.337+.055*bear,.435,.075,bear?0x61c7af:0xff8b77);
 for(int s:{-1,1}){
  float bump=.154*max(0.f,s*sw);
  float fx=x+s*(.316+.116*sit+.1*sw);
  float fy=y+.136+bump+.183*sit;
  ball(fx,fy,z+.48,.271+.05*bear,.161+.055*bear,.231,fur,-.13*s+.23*sw);
  if(sit>.2)ball(fx,fy,z+.702,.136,.099,.04,inner);
  bool inside=s==direction;
  float w=inside?reach:wave;
  float a=s*(.35+.1*s*sw+w*(1.61+.28*sinf(7*T))+apple*inside*.86);
  float ax=x+s*(.467+.11*bear),ay=y+1.047+breath;
  float px=ax+sin(a)*.565,py=ay-cos(a)*.565;
  ball((ax+px)*.5,(ay+py)*.5,z+.28,.181,.408,.182,fur,a);
  ball(px,py,z+.48,.18,.192,.155,fur);
 }
 ball(x,h,z+.214,.795+.12*bear,.715+.07*bear,.57,fur);
 if(bear)ball(faceX,h-.2,z+.762,.411,.299,.088,0xffd691);
 eyes(faceX,h+.047,z+.847,1,gazeX,gazeY,blink,1);
 ball(faceX,h-.108,z+.894,bear?.154:.098,bear?.095:.069,.06,bear?ink:0xed7d8a);
 smile(faceX,h-.286,z+.903,1,voice,1);
 if(!bear){
  ball(x,y+1.092+breath,1.884,.155,.091,.02,0xffcf47);
  for(int s:{-1,1})ball(x+s*.148,y+1.088+breath,1.813,.144,.115,.046,0xffb42d,s*.42);
 }
 if(apple>.001){
  float ax=x-.53-.39*(1-apple),ay=h-.46+.09*sin(5*T)-.96*(1-apple);
  ball(ax,ay,2.1,.252,.244,.22,0xed3540);
  ball(ax+.026,ay+.23,2.17,.024,.11,.01,ink,-.28);
  ball(ax+.112,ay+.28,2.19,.114,.051,.02,0x77c936,.4);
  ball(ax-.105,ay+.083,2.31,.044,.068,.02,0xffabaa,-.3);
 }
}
void star(float x,float y,float r,float voice,float mood,float glow){
 float rot=.066*sinf(T*2.46);
 halo(x,y,2.02*r,0xffda48,.23+.32*glow);
 // Five tapered arms with rounded tips, joined by a domed center.
 for(int i=0;i<5;i++){
  float a=rot+i*pi*.4f;
  for(int j=0;j<=15;j++){
   float q=j/15.f,offset=(.245+.633*q)*r,width=(.353-.231*q)*r;
   ball(x+offset*sinf(a),y+offset*cosf(a),3+.02f*(1-q),width,width,width*.52,0xffbd20,0,1.05);
  }
 }
 ball(x,y,3.16,.594*r,.59*r,.192,0xffd52e,0,1+.09*glow);
 eyes(x,y+.058*r,3.4,r*.77,-.73,.44,powf(max(0.f,cosf(1.95*T+.6)),90),mood);
 smile(x,y-.204*r,3.49,r*.91,voice,mood);
 for(int i=0;i<7;i++){
  float a=i*2*pi/7+.28*T,b=r*(1.15+.21*sinf(i*1.73+T*2)),v=(.054+.047*sin(4*T+i))*r;
  float px=x+cosf(a)*b,py=y+sinf(a)*b;
  ball(px,py,3.6,.014*r,v,.01,0xfff6aa);
  ball(px,py,3.6,v*.76,.014*r,.01,0xfff6aa);
 }
}
void birds(float t){
 for(int s:{-1,1}){
  float x=3.05+4*step(34,39)+s*.71+.42*sinf(.88*t+s),y=3.33+s*.316+.26*cosf(2.57*t+s);
  int feather=s==1?0x38bceb:0xf39936;
  ball(x,y,.03,.341,.309,.197,feather);
  ball(x-.092,y-.11,.19,.223,.163,.056,0xffefc5);
  ball(x+.271,y,.22,.119,.246,.067,feather,1.17+.62*sinf(10*T+s));
  ball(x-.194,y+.061,.236,.044,.067,.025,ink);
  ball(x-.317,y,.212,.116,.049,.04,0xffb522);
 }
}
int main(){
 float bx,bz,tx,tz,sx,sy,r,bv,tv,sv,wx,wt,rest,apple,reach,mood,scroll,walk,shine,bgx,bgy,tgx,tgy;
 while(scanf("%f%d%f%f%f%f%f%f%f%f%f%f%f%f%f%f%f%f%f%f%f%f%f%f%f%f%f%f",&T,&scene,&S,&cx,&cy,&bx,&bz,&tx,&tz,&sx,&sy,&r,&bv,&tv,&sv,&wx,&wt,&rest,&apple,&reach,&mood,&scroll,&walk,&shine,&bgx,&bgy,&tgx,&tgy)==28){
  sky(scroll);
  float slope=scene==4?.075*(1-step(183,193)):0;
  if(scene==1&&T<39)birds(T);
  if(bx>-8)friend3d(false,bx,.68+slope*bx,bz,walk,bgx,bgy,bv,wx,rest,0,reach);
  if(tx<8)friend3d(true,tx,.68+slope*tx,tz,walk,tgx,tgy,tv,wt,rest,apple,0);
  if(r>.01)star(sx,sy,r,sv,mood,shine);
  if(fwrite(pic,1,sizeof(pic),stdout)!=sizeof(pic))return 1;
 }
}
