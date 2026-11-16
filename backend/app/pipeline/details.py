"""Conservative acoustic/primary-pass detail candidates; no reference access."""
import numpy as np

HATS = ('closed_hat', 'open_hat', 'pedal_hat')
CYMBALS = ('crash', 'ride', 'china', 'splash')
HAT_METHODS = ('identity', 'primary_articulation', 'primary_cymbals', 'primary_metal',
               'sustain050', 'sustain075', 'sustain100', 'pedal_closed')


def hat_features(path, events):
    import soundfile as sf
    from scipy.signal import butter, sosfiltfilt
    if not any(e['instrument'] in HATS for e in events):
        return [None] * len(events)
    wave, sr = sf.read(path, dtype='float32', always_2d=True)
    if sr <= 6000:
        return [None] * len(events)
    wave = wave.mean(axis=1)
    high = sosfiltfilt(butter(3, 3000, btype='highpass', fs=sr, output='sos'), wave) if len(wave) > 32 else np.zeros_like(wave)
    def power(w, a, b):
        clip = w[max(0,int(a*sr)):max(0,int(b*sr))]
        return float(np.mean(clip**2)) if len(clip) else 0.
    result = []
    metal = [e['onset'] for e in events if e['instrument'] in HATS+CYMBALS]
    crashes = [e['onset'] for e in events if e['instrument'] in CYMBALS]
    for e in events:
        t = e['onset']
        if e['instrument'] not in HATS:
            result.append(None); continue
        pre = power(high, t-.06, t-.02)
        early = max(0., power(high,t+.005,t+.045)-pre)
        late = max(0., power(high,t+.065,t+.125)-pre)
        result.append(dict(ratio=late/max(early,1e-12), high_fraction=early/max(power(wave,t+.005,t+.045),1e-12),
                           clean=not any(t-.5 < p < t-.05 for p in crashes) and not any(t+.05 < p < t+.125 for p in metal)))
    return result


def reclassify_hats(events, method, *, primary=(), features=None):
    if method not in HAT_METHODS:
        raise ValueError('Unknown detail policy')
    if features is not None and len(features) != len(events):
        raise ValueError('Features do not match events')
    result = []
    for index, event in enumerate(events):
        item = dict(event)
        name = event['instrument']
        allowed = HATS if method == 'primary_articulation' else CYMBALS if method == 'primary_cymbals' else HATS+CYMBALS
        if method.startswith('primary_') and name in allowed:
            nearby = [p for p in primary if p['instrument'] in allowed and abs(p['onset']-event['onset']) <= .05]
            if nearby:
                item['instrument'] = min(nearby,key=lambda p:abs(p['onset']-event['onset']))['instrument']
        elif method.startswith('sustain') or method == 'pedal_closed':
            f = features[index] if features is not None else None
            if f and f['clean'] and f['high_fraction'] >= .20:
                if method.startswith('sustain') and name == 'closed_hat' and f['ratio'] >= int(method[-3:])/100:
                    item['instrument'] = 'open_hat'
                elif method == 'pedal_closed' and name == 'pedal_hat' and f['ratio'] < .25:
                    item['instrument'] = 'closed_hat'
        result.append(item)
    return result


def clean_toms(path, events, method):
    from backend.app.pipeline.toms import TOMS, centroids, reassign
    if method in ('identity','spectral_adaptive'):
        return reassign(events,centroids(path,events),method)
    if method not in ('clean_centroid','clean_peak'):
        raise ValueError('Unknown clean tom policy')
    clean = [i for i,e in enumerate(events) if e['instrument'] in TOMS and not any(
        (p['instrument'] == 'kick' and abs(p['onset']-e['onset'])<=.05) or
        (p['instrument'] in CYMBALS and abs(p['onset']-e['onset'])<=.16) for p in events)]
    selected = [events[i] for i in clean]
    if method == 'clean_centroid':
        features = centroids(path,selected)
    else:
        import soundfile as sf
        wave,sr=sf.read(path,dtype='float32',always_2d=True)
        wave=wave.mean(axis=1);features=[]
        for event in selected:
            clip=wave[max(0,int((event['onset']+.02)*sr)):max(0,int((event['onset']+.16)*sr))]
            if len(clip)<16:
                features.append(float('nan'));continue
            power=abs(np.fft.rfft(clip*np.hanning(len(clip))))**2
            hz=np.fft.rfftfreq(len(clip),1/sr)
            band=(hz>=80)&(hz<=500)
            features.append(float(hz[band][np.argmax(power[band])]) if np.max(power[band],initial=0)>1e-12 else float('nan'))
    changed=reassign(selected,features,'spectral_adaptive')
    result=[dict(e) for e in events]
    for index,event in zip(clean,changed):result[index]=event
    return result
