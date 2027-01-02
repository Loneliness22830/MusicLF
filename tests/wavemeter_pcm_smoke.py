"""Exercise all supported PCM formats, rates and channel layouts with synthetic data."""
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"/"native"))
import numpy as np
from PySide6.QtCore import QByteArray
from PySide6.QtMultimedia import QAudioBuffer,QAudioFormat
from wavemeter import audio_features, BANDS


def reference(raw, channels, rate, dtype, offset, scale):
    # Independent straightforward interleaved reference.
    x=np.frombuffer(raw,dtype=dtype).reshape(-1,channels)[-4096:]
    x=np.nan_to_num(np.clip((x.astype(np.float32)-offset)/scale,-1,1),nan=0.,posinf=0.,neginf=0.)
    rms=float(np.sqrt(np.mean(x*x)))
    amp=min(1.,rms**.6*1.65)
    if rms < .00005:return np.zeros(4+BANDS)
    if len(x)<32:return np.array([amp]+[0.]*(3+BANDS))
    x=x[-2048:]
    n=len(x)
    power=(np.abs(np.fft.rfft((x-x.mean(axis=0))*np.hanning(n)[:,None],axis=0))**2).mean(axis=1)
    power[0]=0
    total=power.sum()
    if total<=1e-12:return np.array([amp]+[0.]*(3+BANDS))
    hz=np.fft.rfftfreq(n,1/rate)
    bands=[min(1.,amp*np.sqrt(power[(hz>=lo)&(hz<hi)].sum()/total)*1.2)
           for lo,hi in ((0,250),(250,2200),(2200,rate/2+1))]
    edges=np.geomspace(45.,16000.,BANDS+1);edges[0]=0
    idx=np.clip(np.searchsorted(edges,hz,side="right")-1,0,BANDS-1)
    bars=np.minimum(1.,amp*np.sqrt(np.bincount(idx,weights=power,minlength=BANDS)/total)*2.4)
    return np.r_[amp,bands,bars]


def run():
    rng=np.random.default_rng(781)
    S=QAudioFormat.SampleFormat
    count=0
    for form,dtype,offset,scale in ((S.UInt8,np.uint8,128,128),(S.Int16,np.int16,0,32768),
                                  (S.Int32,np.int32,0,2147483648),(S.Float,np.float32,0,1)):
        for channels in (1,2,6):
            for rate in (8000,44100,48000,96000):
                for length in (16,1024,2048,8193):
                    fmt=QAudioFormat();fmt.setSampleRate(rate);fmt.setChannelCount(channels);fmt.setSampleFormat(form)
                    values=rng.uniform(-.98,.98,(length,channels))
                    if form==S.Float:
                        values.flat[:3]=[np.nan,np.inf,-np.inf]
                    raw=(values*scale+offset).astype(dtype).tobytes()
                    buffer=QAudioBuffer(QByteArray(raw),fmt)
                    got=audio_features(buffer)
                    want=reference(raw,channels,rate,dtype,offset,scale)
                    assert np.allclose(got,want,atol=1e-6), (form,channels,rate,length)
                    count+=1
    assert audio_features(QAudioBuffer())==(0.,)*(4+BANDS)
    print(f"OK: {count} PCM combinations match the interleaved reference (including non-finite float input).")


if __name__=="__main__":
    run()
