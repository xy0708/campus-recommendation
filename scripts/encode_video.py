import sys,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.deps'))
import imageio_ffmpeg
f=imageio_ffmpeg.get_ffmpeg_exe();src=ROOT/'assets/demo';tmp=ROOT/'runtime/encoded';tmp.mkdir(parents=True,exist_ok=True)
parts=[]
for i,t in enumerate(json.loads((src/'durations.json').read_text()),1):
 p=tmp/f'{i:02d}.mp4'
 subprocess.run([f,'-y','-loop','1','-i',str(src/f'{i:02d}.png'),'-t',str(t),'-vf','fps=10','-c:v','libx264','-pix_fmt','yuv420p',str(p)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 parts.append(p)
listing=tmp/'concat.txt';listing.write_text('\n'.join("file '"+p.as_posix()+"'" for p in parts),encoding='utf-8')
subprocess.run([f,'-y','-f','concat','-safe','0','-i',str(listing),'-c','copy',str(ROOT/'deliverables/演示视频_带字幕.mp4')],check=True)
