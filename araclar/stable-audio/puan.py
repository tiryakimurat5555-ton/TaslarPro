# Adayları ölçer: her adayda en iyi parçayı (hayvan 2,55 sn, küçük canlı 3,5 sn, gündelik 3,8 sn, koşu 2,2 sn) bulur, tarife uyumunu
# CLAP ile, teknik niteliğini zarfla puanlar. Kullanım: python puan.py liste.txt <aday klasörü> <puan.json> <clap klasörü>
import json, os, glob, sys, wave, numpy as np, onnxruntime as ort
from scipy.signal import resample_poly
from tokenizers import Tokenizer
L, H, CIK, M = sys.argv[1:5]
SR = 44100
BOY = {'hayvan': 2.55, 'kucuk': 3.5, 'gundelik': 3.8, 'kosu': 2.2, 'ui': 1.6}
o = ort.SessionOptions(); o.intra_op_num_threads = 2
A = ort.InferenceSession(M + '/onnx/audio_model.onnx', o); T = ort.InferenceSession(M + '/onnx/text_model.onnx', o)
tk = Tokenizer.from_file(M + '/tokenizer.json'); tk.no_padding(); tk.no_truncation()
_h = lambda f: np.where(f >= 1000, 15 + np.log(np.maximum(f, 1e-9) / 1000) * 27 / np.log(6.4), 3 * f / 200)
_f = lambda m: np.where(m >= 15, 1000 * np.exp(np.log(6.4) / 27 * (m - 15)), 200 * m / 3)
fq = np.linspace(0, 24000, 513); mf = _f(np.linspace(_h(np.array(50.)), _h(np.array(14000.)), 66)); df = np.diff(mf)
sl = mf[None] - fq[:, None]; FB = np.maximum(0, np.minimum(-sl[:, :-2] / df[:-1], sl[:, 2:] / df[1:])) * (2 / (mf[2:] - mf[:-2]))[None]
nz = lambda x: x / np.linalg.norm(x, axis=-1, keepdims=True)
def ses_vek(y):
    z = resample_poly(y / (abs(y).max() + 1e-9) * .7, 160, 147); n = 480000
    z = np.tile(z, n // len(z)) if len(z) < n else z[:n]; z = np.pad(z, (0, n - len(z))); z = np.pad(z, 512, mode='reflect')
    w = np.hanning(1025)[:-1]; X = np.lib.stride_tricks.sliding_window_view(z, 1024)[::480] * w
    x = (10 * np.log10(np.maximum(np.abs(np.fft.rfft(X, axis=1)) ** 2 @ FB, 1e-10)))[None, None].astype(np.float32)
    g = {i.name: (x if 'features' in i.name else np.zeros((1, 1), bool)) for i in A.get_inputs()}
    return nz(A.run(None, g)[0])[0]
def yazi_vek(s):
    e = tk.encode(s); d = {'input_ids': e.ids, 'attention_mask': e.attention_mask}
    return nz(T.run(None, {i.name: np.array([d[i.name]], dtype=np.int64) for i in T.get_inputs()})[0])[0]
def oku(f):
    with wave.open(f) as w: a = np.frombuffer(w.readframes(w.getnframes()), '<i2').reshape(-1, w.getnchannels()) / 32768
    return a.mean(1)
OL = np.stack([yazi_vek(s) for s in ('a person speaking', 'music with drums', 'white noise and static hiss', 'electronic synthesizer beep')])
D = json.load(open(CIK)) if os.path.exists(CIK) else {}
for l in open(L, encoding='utf-8'):
    if l[0] == '#' or not l.strip(): continue
    ad, s, sn, pr = l.strip().split('|')
    W = [f for f in sorted(glob.glob(f'{H}/{ad}_*.wav')) if os.path.basename(f)[:-4].rsplit('_', 1)[0] == ad and os.path.basename(f)[:-4] not in D]
    if not W: continue
    te = yazi_vek(pr)
    for f in W:
        y = oku(f); w = 441; n = len(y) // w
        env = np.sqrt((y[:n * w].reshape(n, w) ** 2).mean(1)) + 1e-7; ed = 20 * np.log10(env); tepe = ed.max()
        boy = BOY.get(s); par = [(0, len(y) / SR)]
        if boy:
            acik = ed > max(tepe - 24, np.percentile(ed, 15) + 6); bas = []; son = -99
            for i in np.where(acik)[0]:
                if i - son > 18: bas.append(i)
                son = i
            P = []
            for b in bas:
                k = acik[b:b + int(boy * 100)]; e = b + int(np.where(k)[0][-1]) + 1
                if e - b < 4: continue
                P.append((float((env[b:e] ** 2).sum()), b, e, bool(e < n - 2 and e - b >= int(boy * 100) - 1)))
            P.sort(reverse=True); par = [(max(0, b / 100 - .02), min(e / 100 + .06, len(y) / SR)) for _, b, e, _ in P[:3]] or par
        en = None
        for b, e in par:
            z = y[int(b * SR):int(e * SR)]
            if len(z) < 2000: continue
            v = ses_vek(z); c = float(v @ te); ol = float((OL @ v).max()); q = ed[int(b * 100):max(int(b * 100) + 1, int(e * 100))]
            S = np.abs(np.fft.rfft(z)) ** 2; fr = np.fft.rfftfreq(len(z), 1 / SR)
            r = dict(ad=ad, sinif=s, bas=round(b, 2), son=round(e, 2), clap=round(c, 3), olumsuz=round(ol, 3), tepe=round(float(q.max()), 1),
                     taban=round(float(np.percentile(ed, 10) - tepe), 1), tiz=round(100 * float(S[fr > 6000].sum() / S.sum()), 1), pes=round(100 * float(S[fr < 120].sum() / S.sum()), 1))
            p = c - .35 * max(0, ol - .15)
            if s in ('hayvan', 'kucuk', 'gundelik'): p -= .004 * max(0, 22 + r['taban'])
            if s not in ('dongu', 'ortam') and e - b < (.35 if s != 'ui' else .02): p -= .06
            if r['tepe'] < -32: p -= .1
            r['puan'] = round(p, 3)
            if en is None or r['puan'] > en['puan']: en = r
        if en: D[os.path.basename(f)[:-4]] = en
    json.dump(D, open(CIK, 'w'))
json.dump(D, open(CIK, 'w')); print(len(D), 'aday ölçüldü')
