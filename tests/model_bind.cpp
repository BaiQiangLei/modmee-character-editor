// Which bones of the lead an imported character copies (Link::bind of model_pose.inc, cut in by model_import.py), and where its hips are
// in the end. The rig here has the bone "root" above "skel_root", as the game's have: what turns there turns the whole body.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <iterator>
#include <string>
#include <vector>
#include "core/model_motion.hpp"
using namespace std;
struct {bool imported_turns=false,imported_fingers=false;}g_cfg;
struct CfBone{const char* name;int grp;int field=-1;};
const CfBone CF_BONES[]={{"gm_u01_c_spine4_cf",2}};
struct StSkel{uintptr_t obj=0;int n=0;uint32_t count=0;};
struct Rig {
 vector<string> names;vector<float> local;vector<int16_t> map;uintptr_t part;
 Rig(bool top,uintptr_t p):part(p){
  if(top)names.push_back("root");
  for(auto n:{"skel_root","skel_pelvis","skel_head","skel_l_upperarm","skel_r_upperarm","skel_l_thigh","skel_r_thigh","skel_spine0","skel_spine1",
      "skel_spine2","skel_spine3","skel_neck1","skel_l_forearm","skel_r_forearm","skel_l_hand","skel_r_hand","skel_l_calf","skel_r_calf"})names.push_back(n);
  for(auto s:{"l","r"})for(int i=0;i<5;++i)for(int j=0;j<(i?4:3);++j)names.push_back(string("skel_")+s+"_finger"+to_string(i)+to_string(j));
  local.assign(names.size()*12,0.f);for(size_t i=0;i<names.size();++i){local[i*12+3]=1.f;map.push_back(int16_t(i));}}
 int bone(const string& n)const{auto i=find(names.begin(),names.end(),n);return i==names.end()?-1:int(i-names.begin());}
 void turn(const char* n,float degrees){float* p=&local[bone(n)*12];p[0]=p[1]=0;p[2]=sin(degrees*.00872664626f);p[3]=cos(degrees*.00872664626f);}
 // where the hips look: every bone from the top down to them turns about the same axis here
 float hips()const{float a=0;for(auto n:{"root","skel_root","skel_pelvis"})if(bone(n)>=0){const float* p=&local[bone(n)*12];a+=2.f*atan2(p[2],p[3]);}return remainder(a*57.29578f,360.f);}
 float at(int axis)const{float a=0;for(auto n:{"root","skel_root","skel_pelvis"})if(bone(n)>=0)a+=local[bone(n)*12+4+axis];return a;}
};
vector<string> ids;
int st_bone_id(const char* n){auto i=find(ids.begin(),ids.end(),n);if(i==ids.end()){ids.push_back(n);return int(ids.size())-1;}return int(i-ids.begin());}
int un_bone_idx(uintptr_t obj,int id){return reinterpret_cast<const Rig*>(obj)->bone(ids[id]);}
template<class T>bool rd(uintptr_t a,T& v){v=T(reinterpret_cast<const Rig*>(a-0x18)->part);return true;}
void logf(const char*,...){}
using modmee::motion::Mapping;
using modmee::motion::Motion;
using modmee::motion::capacity;
// MODEL_BIND
StSkel open(Rig& r){return {uintptr_t(&r),int(r.names.size()),uint32_t(r.names.size())};}
bool has(const Link& l,const Rig& r,const char* n){for(int i=0;i<l.count;++i)if(l.joint[i].target==r.bone(n))return true;return false;}
int main(){
 auto run=[](Rig& lead,Rig& model,bool on,bool garment=false,int kind=-1){
  g_cfg.imported_turns=on;Link l;l.garment=garment;l.layerKind=kind;assert(l.bind(open(lead),open(model)));
  Motion m;assert(m.sample(l,lead.map.data(),int(lead.names.size()),lead.local.data()));
  vector<modmee::motion::Baseline> state(4096);
  assert(m.apply(model.local.data(),model.map.data(),int(model.names.size()),int(model.names.size()),state.data()));
  return l;};
 auto lead=[](float top,float below){Rig r(true,11);r.turn("root",top);r.turn("skel_root",below);r.local[r.bone("root")*12+4]=top?.2f:0.f;r.turn("skel_l_finger10",40.f);return r;};
 for(bool on:{false,true}){
  Rig a=lead(0,25),b(true,22);auto l=run(a,b,on);                 // walking: the turn is in skel_root, both follow
  assert(abs(b.hips()-25.f)<.1f&&has(l,b,"skel_root")&&has(l,b,"root")==on&&l.root==-1);
  assert(abs(b.local[b.bone("skel_l_finger10")*12+2]-sin(40*.00872664626f))<1e-5f);
 }
 {Rig a=lead(150,10),b(true,22);run(a,b,false);assert(abs(a.hips()-160.f)<.1f&&abs(b.hips()-10.f)<.1f&&b.at(0)==0.f);}      // as in 0.42.7: 150 degrees off
 {Rig a=lead(150,10),b(true,22);run(a,b,true);assert(abs(b.hips()-160.f)<.1f&&abs(b.at(0)-.2f)<1e-6f);                       // imported_turns=1: as the player
  Rig c=lead(0,10);run(c,b,true);assert(abs(b.hips()-10.f)<.1f&&b.at(0)==0.f);}                                            // ... and back again
 {Rig a=lead(150,10),b(false,22);auto l=run(a,b,true);assert(abs(b.hips()-10.f)<.1f&&!has(l,b,"root"));}                    // a rig without it: as before
 for(int kind:{0,20}){                                                                                                        // a garment keeps its own way
  Rig a=lead(150,10),b(true,22),c(true,22);auto l=run(a,b,false,true,kind),m=run(a,c,true,true,kind);
  assert(l.count==m.count&&!has(m,c,"root")&&l.root==m.root&&m.root==c.bone("skel_root")&&b.local==c.local);
 }
 // The last joint of the fingers (a thumb has three, the others four): for an imported character with imported_fingers=1 only.
 for(bool on:{false,true})for(bool garment:{false,true})for(int kind:{0,20}){
  g_cfg.imported_fingers=on;
  Rig a(true,11),b(true,22);for(auto s:{"l","r"})for(int i=0;i<5;++i)for(int j=0;j<(i?4:3);++j)a.turn((string("skel_")+s+"_finger"+to_string(i)+to_string(j)).c_str(),10.f*i+j+5.f);
  auto l=run(a,b,false,garment,kind);
  for(auto s:{"l","r"})for(int i=0;i<5;++i)for(int j=0;j<4;++j){
   const string n=string("skel_")+s+"_finger"+to_string(i)+to_string(j);if(b.bone(n)<0){assert(!i&&j==3);continue;}
   const bool want=garment?kind>14&&j<3:j<3||on;
   assert(has(l,b,n.c_str())==want);assert(abs(b.local[b.bone(n)*12+2]-(want?sin((10.f*i+j+5.f)*.00872664626f):0.f))<1e-5f);
  }
 }
 // A character imported before 0.42.9 has flat hands: no skin of it hangs on a finger joint (character_fingers.py). With the switches of
 // 0.42.9 at 1 all that carries its skin is where 0.42.8 puts it, to the bit; only the last joints of its long fingers turn, which show nothing.
 {
  Rig a=lead(0,25),b(true,22),c(true,22);float turn=3.f;
  for(auto& n:a.names)if(n!="root")a.turn(n.c_str(),turn+=1.7f);
  g_cfg.imported_fingers=false;run(a,b,false);g_cfg.imported_fingers=true;run(a,c,true);
  int moved=0;
  for(size_t i=0;i<b.names.size();++i){
   const bool same=!memcmp(&b.local[i*12],&c.local[i*12],12*sizeof(float)),last=b.names[i].find("_finger")!=string::npos&&b.names[i].back()=='3';
   assert(same!=last);moved+=!same;
  }
  assert(moved==8);
 }
 g_cfg.imported_fingers=false;
 puts("PASS a character with flat hands, imported before, stands as in 0.42.8 with all switches of 0.42.9 at 1");
 puts("PASS a turn in the bone above skel_root reaches an imported character with imported_turns=1, not with 0; garments are the same with both");
 puts("PASS all joints of the fingers reach an imported character with imported_fingers=1, the last one of the long fingers not with 0; garments are the same with both");
}
