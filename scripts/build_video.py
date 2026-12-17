import sys,subprocess,textwrap
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'.deps'))
import imageio_ffmpeg
from PIL import Image,ImageDraw,ImageFont
ff=imageio_ffmpeg.get_ffmpeg_exe();rt=ROOT/'runtime';out=ROOT/'deliverables'
frames=rt/'video_final';frames.mkdir(exist_ok=True)
font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',27)
small=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',19)
scenes=[('slides/幻灯片1.PNG',15,'校园社群推荐与内容审核平台。代码、数据、实验结果与运行说明一并交付。',False),
('slides/幻灯片2.PNG',15,'本项目保留教师合成数据，包含登录、发布、推荐流和审核记录四个页面。',False),
('ui_login.jpg',15,'实际页面：使用演示用户编号进入系统。在线审核后端为DeepSeek。',True),
('ui_collaborative.jpg',20,'实际页面：推荐排除已读物品，理由列出历史内容及协同相似度。',True),
('ui_publish.jpg',20,'实际页面：正常内容通过审核后发布。JSON中保留模型来源和证据索引。',True),
('ui_audit.jpg',25,'实际页面：广告被拦截，审核记录保留原文证据。正常内容没有违规片段。',True),
('slides/幻灯片4.PNG',25,'分类搜索24组参数，聚类搜索18组。参数选择使用独立验证集，并补充三随机种子复测。',False),
('slides/幻灯片5.PNG',20,'原SocialMF冷启动为0.01，修正后0.03。组合方案并非所有指标都提高。',False),
('slides/幻灯片7.PNG',20,'实际HTTP测量：预热100次，再测200次。P95由35.03降至31.86毫秒。',False),
('slides/幻灯片8.PNG',15,'11项测试通过。所有结果可追溯；队友负责仓库同步、分支维护和版本提交。',False)]
parts=[];sub=[];clock=0
for i,(name,seconds,caption,isui) in enumerate(scenes,1):
 im=Image.open(rt/name).convert('RGB')
 if isui:
  limit=680 if 'audit' in name or 'publish' in name else 450 if 'login' in name else im.height
  im=im.crop((0,0,im.width,min(limit,im.height)))
 canvas=Image.new('RGB',(1280,720),'#102E32');im.thumbnail((1240,590));canvas.paste(im,((1280-im.width)//2,20))
 draw=ImageDraw.Draw(canvas)
 lines=textwrap.wrap(caption,40)
 draw.rectangle((0,616,1280,720),fill='#102E32')
 for j,line in enumerate(lines):draw.text((35,630+j*36),line,font=font,fill='white')
 if isui:draw.text((25,4),'实际页面截图',font=small,fill='#B6D9D2')
 png=frames/f'{i:02d}.png';mp4=frames/f'{i:02d}.mp4';canvas.save(png)
 cmd=[ff,'-y','-loop','1','-i',str(png),'-t',str(seconds),'-vf','fps=10','-c:v','libx264','-preset','veryfast','-crf','21','-pix_fmt','yuv420p',str(mp4)]
 subprocess.run(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
 parts.append(mp4)
 def stamp(t):return f'{int(t//3600):02}:{int(t//60%60):02}:{int(t%60):02},000'
 sub.append(f'{i}\n{stamp(clock)} --> {stamp(clock+seconds)}\n{caption}\n');clock+=seconds
 (out/'演示字幕.srt').write_text('\n'.join(sub),encoding='utf-8-sig')
playlist=frames/'concat.txt';playlist.write_text('\n'.join("file '"+p.as_posix()+"'" for p in parts),encoding='utf-8')
subprocess.run([ff,'-y','-f','concat','-safe','0','-i',str(playlist),'-c','copy','-movflags','+faststart',str(out/'演示视频_带字幕.mp4')],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
print('VIDEO_SECONDS',clock)
