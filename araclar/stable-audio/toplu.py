import sys,os,time,glob
R='/tmp/sa/r/optimized/tflite';sys.path[:0]=[R,R+'/scripts'];sys.argv=['x']+sys.argv[1:]
import numpy as np, sa3_tflite as S
from sa3_tflite import P,ensure_local
L=[l.strip().split('|') for l in open(sys.argv[1]) if l.strip() and l[0]!='#'];cik=sys.argv[2];s0=int(sys.argv[3]);n=int(sys.argv[4])
os.makedirs(cik,exist_ok=True)
tok=P.Tokenizer();t5=P.T5GemmaTFLite(ensure_local(S.T5_REL),2);C={}
for ad,_,sn,pr in L:
    i,m=tok(pr);C[ad]=(np.array(t5(i,m)),m.astype(np.float32))
del t5;S._free();print('t5 tamam',flush=True)
dit=None;dec=S.RungDecoder(ensure_local(S.dec_rel('same-l','w8a8')),threads=2,trim=S.RUNG_TRIM['same-l'],max_rung=None)
sig=P.build_pingpong_schedule(8,1.0);t=time.time();k=0
for tur in range(s0,s0+n):
  for ad,_,sn,pr in L:
    f=f'{cik}/{ad}_{tur}.wav'
    if os.path.exists(f): continue
    sec=float(sn);T=S.valid_T_lat(sec);h,m=C[ad]
    if dit is None: dit=S.make_dit_backend(ensure_local(S.dit_rel('medium','w8a8')),T,h,m,sec,2,cfg=1.0,apg=1.0,null_hidden=None,null_mask=None,local_add_cond=None,batched=False)
    else: dit.set_conditioning(T,h,m,sec)
    x0,sn_=P.make_noise(T,8,tur*1000+len(ad)*7+sum(map(ord,ad)))
    la=P.sample(dit,x0,sn_,sig,None,None,on_step=None,paste_back=None)
    a=dec.decode(la)[:,:,:int(sec*44100)][0];P.save_wav(f+'.t',a);os.rename(f+'.t',f)
    k+=1
    if k%25==0: print(tur,ad,k,round((time.time()-t)/k,2),'sn/ses',flush=True)
print('BITTI',k,flush=True)
