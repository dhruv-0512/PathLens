"""Render measured Stage A charts from audited CSVs using Mint's system Pycairo."""
import csv
import json
from pathlib import Path
import cairo

OUT = Path(__file__).resolve().parents[1]/"docs/results/stage-a"
W, H = 900, 650
ink, mute, rule, pale = "142D40", "455E70", "CAD6DE", "F1F6F8"
colors = {"upper":"16659D", "lower":"B34A18", "shared":"00776D", "healthy":"677C89"}


def data(name):
    with (OUT/(name+".csv")).open() as f:
        return list(csv.DictReader(f))


def color(hexcode):
    c.set_source_rgb(*(v/255 for v in bytes.fromhex(hexcode)))


def text(x,y,s,size=13,shade=ink,bold=False,anchor=0):
    c.select_font_face("Liberation Sans",0,int(bold))
    c.set_font_size(size)
    color(shade)
    c.move_to(x-anchor*c.text_extents(s).x_advance,y)
    c.show_text(s)


def box(x,y,w,h,col):
    color(col)
    c.rectangle(x,y,w,h)
    c.fill()


def line(x,y,u,v,col=rule,width=1):
    color(col)
    c.set_line_width(width)
    c.move_to(x,y)
    c.line_to(u,v)
    c.stroke()


def dot(x,y,r,col):
    color(col)
    c.arc(x,y,r,0,6.283186)
    c.fill()


def start(i, title, note):
    box(0,0,W,H,"FFFFFF")
    text(42,34,"TOMONET-X    /    STAGE A     •     MEASURED UDP",12,colors["shared"],True)
    text(858,34,f"FIGURE  {i}   /   3",12,mute,True,1)
    text(42,72,title,26,ink,True)
    text(42,98,note,14,mute)
    line(42,115,858,115)


def interval(x,y,rate,lo,hi,col):
    a,b = x(lo),x(hi)
    line(a,y,b,y,col,2)
    for point in (a,b):
        line(point,y-4,point,y+4,col,1.4)
    dot(x(rate),y,5,col)


def rates():
    start(1,"Endpoint loss by configured rate and egress",
          "Points show pooled loss across three builds. Bars show pointwise 95% Wilson intervals.")
    for x,s,a in [(42,"Target",0),(123,"Egress",0),(307,"Lost / exposed",1),(443,"Measured  [95% CI]",.5),
                  (684,"Difference from target (percentage points)",.5)]:
        text(x,139,s,12,mute,True,a)
    x = lambda v: 685+v*2400
    for i in range(0,4,2):
        box(38,154+i*102,824,102,pale)
    for j in range(-6,7,2):
        line(x(j/100),154,x(j/100),562,ink if j==0 else rule,1.1 if j==0 else .6)
        text(x(j/100),582,f"{j:+}" if j else "0",12,mute,False,.5)
    cells = data("cells")
    for i,p in enumerate([5,10,25,50]):
        y = 171+i*102
        text(42,y+39,f"{p}%",17,ink,True)
        for b,r in enumerate(r for r in cells if int(r["percent"])==p):
            k, pos = r["condition"],y+b*34
            rate,lo,hi = [float(r[a]) for a in ("rate","low","high")]
            text(123,pos+5,k.title(),14,colors[k],True)
            text(307,pos+5,f'{r["lost"]} / {int(r["n"]):,}',14,ink,False,1)
            text(443,pos+5,f"{rate*100:.2f}  [{lo*100:.2f}, {hi*100:.2f}]%",13,ink,False,.5)
            interval(x,pos,rate-p/100,lo-p/100,hi-p/100,colors[k])
        line(38,y+85,862,y+85)
    text(42,611,"Upper and lower exposures count only the targeted path. Shared exposures include both paths.",13,mute)
    text(42,632,"No losses occurred in 7,680 healthy or unaffected diagnostic sends. The 12 intervals are unadjusted.",13,mute)


def quarter():
    start(2,"The lower-path pilot shortfall did not recur at its original scale",
          "Configured loss of 25%   /   Pooled endpoint estimates and individual Stage A builds")
    x = lambda v: 240+v*1700
    box(40,150,817,60,pale)
    for j in range(5,36,5):
        pos=x(j/100)
        line(pos,147,pos,463,ink if j==25 else rule,1.4 if j==25 else .7)
        text(pos,483,f"{j}%",13,mute,False,.5)
    text(x(.25),137,"Target",12,ink,True,.5)
    info=json.loads((OUT/"audit.json").read_text())
    k,n=info["previous"]
    rows=[("Pilot · lower",k,n,info["previous_wilson"],[],mute)]
    for r in data("cells"):
        if r["percent"]!="25":
            continue
        n = int(r["n"])
        rows.append(("Stage A · "+r["condition"],int(r["lost"]),n,
                     [float(r[key]) for key in ("low","high")],
                     [3*int(r[f"seed_{seed}"])/n for seed in range(51000,51003)], colors[r["condition"]]))
    for i,(label,k,n,ci,builds,col) in enumerate(rows):
        y = 179+79*i
        text(43,y,label,15,col,True)
        text(43,y+20,f"{k}/{n:,}    {100*k/n:.2f}%",13,mute)
        interval(x,y,k/n,*ci,col)
        for v in builds:
            dot(x(v),y+17,3.3,col)
    line(42,505,858,505)
    text(42,532,"Large circles and bars show pooled rates and 95% Wilson intervals. Small dots show the three build rates.",14,ink)
    text(42,559,"The pilot includes uniform and random schedules only. Stage A used fixed exposure. The studies differ in design.",13,mute)
    text(42,583,"Upper and lower each lost 168 of 768 targeted probes. The shared egress lost 387 of 1,536.",13,mute)
    text(42,608,"The equal branch rates do not establish exact equivalence to the configured 25%.",13,mute)


def integrity():
    start(3,"Queue reconciliation and timing across all 39 builds",
          "Columns follow collection order. Each seed repeats the same 13 conditions, starting with a healthy build.")
    win=data("windows")
    qs={int(r["attempt"]):r for r in data("queues") if r["phase"]=="diagnostic"}
    x=lambda i: 141+18.2*i
    for j in range(3):
        text(x(6+j*13),141,f"Schedule seed {51000+j}",13,ink,True,.5)
        for k in range(13):
            text(x(j*13+k),162,["H","U5","10","25","50","L5","10","25","50","S5","10","25","50"][k],10,mute,False,.5)
    text(42,190,"Extra sent",12,ink,True)
    text(42,216,"Extra drops",12,ink,True)
    for i in range(39):
        for j,key in enumerate(("extra_forwarded","extra_drops")):
            v=int(qs[i][key]) if i in qs else None
            y=186+26*j
            box(x(i)-8,y-11,16,22,("16659D","B34A18")[j] if v else pale)
            text(x(i),y+4,"–" if v is None else str(v),12,"FFFFFF" if v else mute,True,.5)
    text(42,249,"Kernel counts above exposed UDP traffic. H = healthy, U = upper, L = lower, S = shared. Numbers denote loss %.",13,mute)
    line(42,268,858,268)
    text(42,297,"Maximum sender schedule lag (ms)",16,ink,True)
    box(540,286,13,11,"91ACBF")
    text(560,297,"Control windows",13,mute)
    box(697,286,13,11,colors["lower"])
    text(717,297,"Diagnostic window",13,mute)
    for v in range(0,1001,250):
        y=526-v*.2
        text(115,y+4,str(v),12,mute,False,1)
        line(130,y,843,y)
    for i in range(39):
        for j in range(2):
            v=max(float(r["max_lag_ms"]) for r in win if int(r["attempt"])==i and (r["phase"]=="diagnostic")==bool(j))
            box(x(i)-7+j*7,526-v*.2,6,v*.2,(colors["lower"] if j else "91ACBF"))
        if i%3==0 or i==38:
            text(x(i),544,str(i),11,mute,False,.5)
    text(485,562,"Attempt number",12,mute,False,.5)
    text(42,596,"Attempt 23 reached 917 ms of sender lag. Schedule lag is distinct from packet transit time.",14,ink)
    text(42,622,"Counts support loss measurement. The experiment did not maintain precise 5 ms spacing throughout.",13,mute)


if __name__ == "__main__":
    pdf = cairo.PDFSurface(str(OUT/"figures.pdf"),W,H)
    for name,render in (("rates",rates),("lower",quarter),("integrity",integrity)):
        c=cairo.Context(pdf)
        render()
        pdf.show_page()
        surface=cairo.ImageSurface(cairo.FORMAT_RGB24,W*2,H*2)
        c=cairo.Context(surface)
        c.scale(2,2)
        render()
        surface.write_to_png(str(OUT/(name+".png")))
    pdf.finish()
