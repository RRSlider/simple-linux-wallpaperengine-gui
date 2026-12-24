import json,sys,time
from pathlib import Path
from PyQt6.QtWidgets import QApplication,QWidget,QLabel,QVBoxLayout,QHBoxLayout,QProgressBar,QPushButton
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import QTimer,Qt
app=QApplication(sys.argv)
win=QWidget();win.setWindowTitle("Wallpaper Engine  •  Live compatibility tests")
win.setStyleSheet("""QWidget{background:#121720;color:#e9eff7;font:15px sans-serif} QLabel#title{font:bold 20px sans-serif} QLabel#info{color:#92cecf} QPushButton{background:#273449;border-radius:6px;padding:8px 16px} QProgressBar{background:#253044;border:0;border-radius:4px;height:8px} QProgressBar::chunk{background:#50d3af;border-radius:4px}""")
lay=QVBoxLayout(win);lay.setContentsMargins(18,16,18,16);lay.setSpacing(10)
def label(name=''):
 l=QLabel();l.setObjectName(name);l.setTextFormat(Qt.TextFormat.PlainText);lay.addWidget(l);return l
status=label('info')
progress=QProgressBar();progress.setTextVisible(False);lay.addWidget(progress)
pic=label();pic.setFixedSize(640,360);pic.setAlignment(Qt.AlignmentFlag.AlignCenter)
title=label('title');title.setFixedWidth(640)
detail=label('info')
row=QHBoxLayout();lay.addLayout(row)
root=Path("checks")
total=len(list((Path("checks")).glob("*.log")))
paused=False;idx=0;last=None;mode='live'
def button(txt,func):
 b=QPushButton(txt);row.addWidget(b);b.clicked.connect(func);return b
def flip():
 global paused
 paused=not paused;pause.setText('Resume' if paused else 'Pause preview')
def change(m):
 global mode,idx,paused
 mode=m;idx=0;paused=False;pause.setText('Pause preview');tick()
pause=button('Pause preview',flip);button('Replay collection',lambda:change('replay'));button('Latest results',lambda:change('live'))
def tick():
 global idx,last
 try:
  entries=[json.loads(line) for line in (root/'results.jsonl').read_text().splitlines()]
 except (OSError,ValueError):return
 total=int(sys.argv[1]) if len(sys.argv)>1 else len(entries)
 count=len(entries)
 ok=sum(r[2]=='Frame captured' for r in entries)
 status.setText(f'GUI VERIFICATION     {count} / {total}       •       {ok} frames       •       {count-ok} to review')
 progress.setRange(0,total);progress.setValue(count)
 if paused or not entries:return
 if mode=='live':
  r=entries[-1]
  if r==last:return
 else:
  r=entries[idx%len(entries)];idx+=1
 last=r
 key,name,result=r
 pix=QPixmap(str(root/(key+'.png')))
 if pix.isNull():pic.setText('No frame captured')
 else:pic.setPixmap(pix.scaled(pic.size(),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
 title.setText(title.fontMetrics().elidedText(name,Qt.TextElideMode.ElideRight,630))
 detail.setText(('REPLAY' if mode=='replay' else 'LATEST')+f'   /   {key}   /   {result}')
timer=QTimer();timer.timeout.connect(tick);timer.start(1100);tick();win.show();app.exec()
