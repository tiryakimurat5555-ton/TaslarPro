# Seçilen Stable Audio seslerini oyuna koyar: python yerlestir.py <aday klasörü> <secilen.json> <eski sesler klasörü>
# Düzey ve biçim (dosya adı, uzantı) eski sese uydurulur: oyundaki bütün düzey ayarları ve oyun/sesler.js olduğu gibi kalır.
# Döngüler ortam-dongu.py / dongu-kes.py / ortam-yon.py ile, adımlar adim-yap.py ile yapılır. Proje kökünde çalıştır.
import sys, os, json, glob, wave, subprocess, tempfile, numpy as np
from scipy.signal import butter, sosfilt, lfilter
from scipy.ndimage import maximum_filter1d, uniform_filter1d
H, SEC, ESKI = sys.argv[1:4]; YALNIZ = set(sys.argv[4:]); SR = 44100; C = 'assets/efekt'
def ff(f, k=1):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ac', str(k), '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(r, np.float32).astype(np.float64)
def duzey(y):  # K ağırlıklı, 100 ms pencereler, en yüksekten 12 dB aşağısı sayılmaz (çok kısa seste de çalışır)
    y = lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585], y)
    y = lfilter([1, -2, 1], [1, -1.99004745483398, .99007225036621], y)
    n = 4410; y = np.pad(y, (n // 2, n)); g = np.convolve(y ** 2, np.ones(n) / n, 'same')[::441]; g = g[g > g.max() / 16]
    return 10 * np.log10(g.mean() + 1e-12)
def sinirla(y, tavan=.79):
    e = maximum_filter1d(np.abs(y), 265); return y * uniform_filter1d(np.minimum(1, tavan / (e + 1e-9)), 265)
CIK = {'hayvan': .30, 'kucuk': .40, 'gundelik': .45, 'kosu': .30, 'ui': .06, 'nesne': .20}
def hazirla(d, f, eski):
    y = ff(f); s = d['sinif']; b, e = d['bas'], d['son']
    if s == 'nesne':
        env = np.sqrt(np.convolve(y ** 2, np.ones(441) / 441, 'same')); i = np.where(env > .05 * env.max())[0]; b, e = max(0, i[0] / SR - .01), min(len(y) / SR, i[-1] / SR + .1)
    if s == 'ui':
        # Kısa arayüz sesi: vuruş dosyanın başında olsun, eskisinden en çok yarı kat uzun sürsün
        env = np.sqrt(np.convolve(y ** 2, np.ones(221) / 221, 'same')); q = env[int(b * SR):int(e * SR)]; b += np.argmax(q > .15 * q.max()) / SR - .004; e = min(e, b + max(.12, len(eski) / SR * 1.5))
    y = y[max(0, int(b * SR)):int(e * SR)].copy()
    y = sosfilt(butter(2, 45, 'hp', fs=SR, output='sos'), y)
    S = np.abs(np.fft.rfft(y)) ** 2; fr = np.fft.rfftfreq(len(y), 1 / SR); t = S[fr > 6000].sum() / S.sum()
    if t > .3: y = y - sosfilt(butter(1, 6000, 'hp', fs=SR, output='sos'), y) * min(.7, .3 + .5 * t)  # çok tizse yumuşat
    if S[fr < 120].sum() / S.sum() > .5:  # çok pes: telefonda da duyulsun diye üst doğuşkan ekle
        m = np.abs(y).max(); y = .6 * y + .4 * m * np.tanh(4 * y / m)
    k = min(int(.004 * SR), len(y) // 8); y[:k] *= np.linspace(0, 1, k)
    k = min(int(CIK[s] * SR), len(y) // 3); y[-k:] *= np.linspace(1, 0, k) ** 1.5
    for _ in range(3): y = sinirla(y * min(30, 10 ** ((duzey(eski) - duzey(y)) / 20)))
    return y
SECIM = json.load(open(SEC)); G = tempfile.mkdtemp(); rapor = []
al = lambda ad: not YALNIZ or ad in YALNIZ
def ortam_duzelt(ad, no):
    # Baştaki/sondaki sessizliği at (döngüde boşluk olmasın), 80 Hz altı uğultuyu kes, tek tük bağıran sesleri yumuşat
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', f'{H}/{no}.wav', '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    a = sosfilt(butter(2, 80, 'hp', fs=SR, output='sos'), np.frombuffer(r, np.float32).reshape(-1, 2).astype(np.float64), axis=0)
    n = 4410; e = 20 * np.log10(np.sqrt((a[:len(a) // n * n].reshape(-1, n * 2) ** 2).mean(1)) + 1e-7); m = np.median(e)
    i = np.where(e > m - 9)[0]; a = a[i[0] * n:(i[-1] + 1) * n]; e = e[i[0]:i[-1] + 1]
    k = np.minimum(0, (m + 7 - e) * .75); k = np.convolve(np.pad(k, 3, mode='edge'), np.ones(7) / 7, 'valid')
    a = a * (10 ** (np.interp(np.arange(len(a)), (np.arange(len(k)) + .5) * n, k) / 20))[:, None]
    a *= .7 / np.abs(a).max()
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-b:a', '320k', f'{G}/{ad}.mp3'], input=a.astype(np.float32).tobytes(), check=True)
def mp3(ad, no): subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f'{H}/{no}.wav', '-b:a', '320k', f'{G}/{ad}.mp3'], check=True)
dongu, adim = [], []
for ad, d in SECIM.items():
    if d['sinif'] in ('dongu', 'ortam', 'adim'):
        if al(ad) or ad == 'adim_toprak': (mp3 if d['sinif'] == 'adim' else ortam_duzelt)(ad, d['no'])
        if al(ad): (adim if d['sinif'] == 'adim' else dongu).append(ad)
        continue
    if not al(ad): continue
    f = [x for x in glob.glob(f'{ESKI}/{ad}.*')][0]; eski = ff(f); u = f.rsplit('.', 1)[1]
    y = hazirla(d, f"{H}/{d['no']}.wav", eski)
    kod = ['-c:a', 'aac', '-b:a', '96k'] if u == 'm4a' else ['-c:a', 'libmp3lame', '-b:a', '128k']
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', *kod, f'{C}/{ad}.{u}'], input=y.astype(np.float32).tobytes(), check=True)
    rapor.append((ad, round(len(y) / SR, 2), round(duzey(y) - duzey(eski), 1)))
K = os.getcwd(); KES = {'motor': (16, -22), 'dron_dongu': (12, -20), 'jenerator': (13, -22)}
for ad in dongu:
    if ad in KES:
        # En sabit 4 sn'lik bölüm: 100 ms düzeyleri en az oynayan yer
        y = ff(f'{G}/{ad}.mp3'); e = 20 * np.log10(np.sqrt((y[:len(y) // 4410 * 4410].reshape(-1, 4410) ** 2).mean(1)) + 1e-7)
        i = min(range(3, len(e) - 45), key=lambda i: e[i:i + 42].std() + .3 * abs(np.median(e[i:i + 42]) - np.median(e)))
        print(subprocess.run([sys.executable, f'{K}/araclar/dongu-kes.py', ad, str(i / 10), str(i / 10 + 4), ad, *map(str, KES[ad])], cwd=G, check=True, capture_output=True, text=True).stdout.strip())
    else: print(subprocess.run([sys.executable, f'{K}/araclar/ortam-dongu.py', ad], cwd=G, check=True, capture_output=True, text=True).stdout.strip())
Y = [a for a in ('dron_dongu', 'ortam_nehir', 'ortam_galeri', 'ortam_kayalik') if a in dongu]
if Y: subprocess.run([sys.executable, 'araclar/ortam-yon.py', *Y], check=True)
if adim: subprocess.run([sys.executable, 'araclar/adim-yap.py', G, *[a[5:] for a in adim]], check=True)
print(len(rapor), 'tek ses;', 'düzeyi 1,5 dB\'den çok sapan:', [r for r in rapor if abs(r[2]) > 1.5])
