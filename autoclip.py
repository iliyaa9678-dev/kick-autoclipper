import json, os, re, subprocess, sys, tempfile, wave, struct
from pathlib import Path

CHANNEL=os.getenv('KICK_CHANNEL','poyouldige')
STATE=Path('state.json')

def run(cmd, capture=False):
    return subprocess.run(list(map(str,cmd)),check=True,text=True,stdout=subprocess.PIPE if capture else None,stderr=subprocess.PIPE if capture else None)

def latest_vod():
    r=run([sys.executable,'-m','yt_dlp','--flat-playlist','--dump-single-json','--playlist-end','5',f'https://kick.com/{CHANNEL}/videos'],True)
    data=json.loads(r.stdout)
    for e in data.get('entries') or []:
        u=e.get('url') or e.get('webpage_url')
        if u and '/videos/' in u: return str(e.get('id') or u),u,e.get('title') or 'Kick stream'
    raise RuntimeError('No public VOD found. Kick playlist extraction may have changed.')

def rank_moments(wav_path, max_clips=2):
    # Heuristic only: rank audio-energy peaks; longer sustained energy => longer clip.
    with wave.open(str(wav_path),'rb') as w:
        rate,channels,width,total=w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getnframes()
        if channels!=1 or width!=2: raise RuntimeError('Expected mono 16-bit WAV.')
        duration_total=total/rate; scores=[]; i=0
        while True:
            raw=w.readframes(rate*5)
            if not raw: break
            n=len(raw)//2
            if n<rate: break
            vals=struct.unpack('<'+'h'*n,raw[:n*2])
            rms=(sum(v*v for v in vals)/n)**0.5
            scores.append((rms,i*5)); i+=1
    if duration_total<30: raise RuntimeError('VOD shorter than 30 seconds.')
    ordered=sorted(scores,reverse=True); chosen=[]
    for score,center in ordered:
        nearby=sum(1 for s,t in scores if abs(t-center)<=30 and s>=score*.55)
        clip_len=max(30,min(60,30+5*max(0,nearby-1)))
        start=max(0,min(duration_total-clip_len,center-clip_len/2))
        if all(abs(start-old_start)>=max(clip_len,old_len)+20 for old_start,old_len in chosen):
            chosen.append((start,clip_len))
        if len(chosen)>=max_clips: break
    return chosen

def crop_filter():
    names=['WEBCAM_X','WEBCAM_Y','WEBCAM_W','WEBCAM_H','GAME_X','GAME_Y','GAME_W','GAME_H']
    missing=[n for n in names if os.getenv(n) is None]
    if missing: raise RuntimeError('Set crop variables in GitHub Actions Variables: '+', '.join(missing))
    v={n:int(os.environ[n]) for n in names}
    # Fixed stacked layout: webcam top, gameplay below. Coordinates refer to source VOD pixels.
    cam=f"crop={v['WEBCAM_W']}:{v['WEBCAM_H']}:{v['WEBCAM_X']}:{v['WEBCAM_Y']},scale=1080:570"
    game=f"crop={v['GAME_W']}:{v['GAME_H']}:{v['GAME_X']}:{v['GAME_Y']},scale=1080:1350"
    return f'[0:v]{cam}[cam];[0:v]{game}[game];[cam][game]vstack=inputs=2[outv]'

def main():
    state=json.loads(STATE.read_text()) if STATE.exists() else {'processed_vod_id':''}
    vid,url,title=latest_vod()
    if vid==state.get('processed_vod_id'): print('Latest VOD already processed.'); return
    with tempfile.TemporaryDirectory() as td:
        d=Path(td); out=d/'vod.%(ext)s'
        run([sys.executable,'-m','yt_dlp','--no-playlist','--merge-output-format','mp4','-f','bv*+ba/b','-o',out,url])
        files=[p for p in d.glob('vod.*') if p.suffix.lower() in ['.mp4','.mkv','.webm','.mov']]
        if not files: raise RuntimeError('Download did not produce a video file.')
        video=files[0]; wav=d/'audio.wav'
        run(['ffmpeg','-y','-i',video,'-vn','-ac','1','-ar','16000','-c:a','pcm_s16le',wav])
        moments=rank_moments(wav); vf=crop_filter()
        for i,(start,length) in enumerate(moments,1):
            clip=d/f'clip_{i}.mp4'
            run(['ffmpeg','-y','-ss',f'{start:.2f}','-i',video,'-t',str(length),'-filter_complex',vf,'-map','[outv]','-map','0:a?','-c:v','libx264','-preset','veryfast','-crf','27','-c:a','aac','-b:a','128k','-movflags','+faststart',clip])
            send_telegram(clip,f'🎬 {title}\nکلیپ {length} ثانیه‌ای از {CHANNEL}\n{url}')
    STATE.write_text(json.dumps({'processed_vod_id':vid},indent=2))

def send_telegram(path,caption):
    import urllib.request
    token=os.environ['TELEGRAM_BOT_TOKEN']; chat=os.environ['TELEGRAM_CHAT_ID']; boundary='----KickClipBoundary'
    body=bytearray()
    for k,val in [('chat_id',chat),('caption',caption),('supports_streaming','true')]:
        body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{val}\r\n'.encode())
    body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="video"; filename="{path.name}"\r\nContent-Type: video/mp4\r\n\r\n'.encode())
    body.extend(path.read_bytes()); body.extend(f'\r\n--{boundary}--\r\n'.encode())
    req=urllib.request.Request(f'https://api.telegram.org/bot{token}/sendVideo',data=bytes(body),headers={'Content-Type':f'multipart/form-data; boundary={boundary}'})
    with urllib.request.urlopen(req,timeout=180) as r: result=json.loads(r.read())
    if not result.get('ok'): raise RuntimeError(f'Telegram upload failed: {result}')

if __name__=='__main__': main()
