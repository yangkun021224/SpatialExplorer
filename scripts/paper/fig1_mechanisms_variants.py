#!/usr/bin/env python3
"""Fig 1 mechanism schematic — 4 variants (serious vector). 2 axes: top-flow on/off x 2 palettes.
Content is identical & honest (PAS lower=better; tau=0.0226; AUROC~0.68; 11/12)."""
from __future__ import annotations
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle
import numpy as np

INK="#1f2937"; GREY="#6b7280"; PANEL_EC="#c9ced6"
GREEN="#15803d"; AMBER="#d97706"; RED="#b91c1c"
TOOLC={"GraphST":"#3b6ea5","BANKSY":"#9d4edd","STAGATE":"#2a9d8f"}
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":12.5,"axes.linewidth":0.9,"svg.fonttype":"none"})
W,H=16.0,9.0

def draw(show_flow, TH1, TH2, out):
    fig=plt.figure(figsize=(W,H),dpi=240)
    ax=fig.add_axes((0,0,1,1)); ax.set_xlim(0,W); ax.set_ylim(0,H); ax.axis("off")
    def box(cx,cy,w,h,fc="white",ec=INK,lw=1.2,r=0.10,al=1.0,z=2):
        ax.add_patch(FancyBboxPatch((cx-w/2,cy-h/2),w,h,mutation_aspect=1,
            boxstyle=f"round,pad=0,rounding_size={r}",fc=fc,ec=ec,lw=lw,alpha=al,zorder=z))
    def txt(x,y,s,fs=12.5,w="normal",c=INK,ha="center",va="center",it=False,z=4):
        ax.text(x,y,s,fontsize=fs,fontweight=w,color=c,ha=ha,va=va,
                style="italic" if it else "normal",zorder=z)
    def arrow(p1,p2,c=GREY,lw=1.4,ms=13):
        ax.add_patch(FancyArrowPatch(p1,p2,arrowstyle="-|>",mutation_scale=ms,lw=lw,color=c,shrinkA=3,shrinkB=3,zorder=1))
    def inset(cx,cy,w,h):
        a=fig.add_axes(((cx-w/2)/W,(cy-h/2)/H,w/W,h/H)); a.set_zorder(3); return a
    def blob(a,seed):
        rng=np.random.default_rng(seed); cols=["#3b6ea5","#e08214","#2a9d8f","#9d4edd"]
        cx=rng.uniform(.2,.8,4); cy=rng.uniform(.2,.8,4)
        for i in range(4):
            xs=np.clip(rng.normal(cx[i],.1,42),0,1); ys=np.clip(rng.normal(cy[i],.1,42),0,1)
            a.scatter(xs,ys,s=6,c=cols[i],edgecolors="none",alpha=.9)
        a.set_xticks([]); a.set_yticks([]); a.set_xlim(0,1); a.set_ylim(0,1)
        for s in a.spines.values(): s.set_edgecolor(PANEL_EC); s.set_linewidth(.8)

    txt(W/2,8.62,"Two blind mechanisms: select the right tool and know when to trust it — without ground truth",fs=17.5,w="bold")

    if show_flow:
        flow=[("Input","unfamiliar tissue\nno ground truth"),("DataScout","profile data\n+ candidates"),
              ("Planner","plan + rank\ntools"),("Analyst","run tools +\ncompute signals"),
              ("Moderator","select · calibrate\n· decide"),("Output","report · confidence\n· honest abstain")]
        xs=np.linspace(1.55,14.45,6); yb=7.55; bw=2.15
        for i,(t,s) in enumerate(flow):
            ec=TH1 if t=="Analyst" else TH2 if t=="Moderator" else INK
            box(xs[i],yb,bw,0.92,ec=ec,lw=1.5 if t in("Analyst","Moderator") else 1.1)
            txt(xs[i],yb+0.17,t,fs=12.5,w="bold",c=ec if t in("Analyst","Moderator") else INK)
            txt(xs[i],yb-0.22,s,fs=9.3,c=GREY)
            if i<5: arrow((xs[i]+bw/2,yb),(xs[i+1]-bw/2,yb),lw=1.5)
        for sx,lab,col in [(xs[3],"①",TH1),(xs[4],"②",TH2)]:
            txt(sx,yb+0.75,"★",fs=15,c=col); txt(sx+0.24,yb+0.75,lab,fs=11,w="bold",c=col,ha="left")
        txt(W/2,6.83,"Ground truth is used only OFFLINE (scoring + one-time calibration) — never in a live decision",fs=10.8,it=True,c=GREY)
        ax.plot([0.3,15.7],[6.5,6.5],color=PANEL_EC,lw=1.0)
        ptop=6.3
    else:
        txt(W/2,7.75,"Ground truth is used only OFFLINE (scoring + one-time calibration) — never in a live decision",fs=11.5,it=True,c=GREY)
        ptop=7.4

    pcy=(ptop+0.4)/2; ph=ptop-0.4
    # ---------- PANEL 1 ----------
    box(4.17,pcy,7.85,ph,fc="#fbfdfd",ec=TH1,lw=1.6,r=0.14,z=0)
    txt(0.5,ptop-0.35,"①  Blind tool selection",fs=14.5,w="bold",c=TH1,ha="left")
    txt(0.5,ptop-0.72,"one GT-free signal picks the pool-optimal tool per dataset",fs=9.4,it=True,c=GREY,ha="left")
    cyc=pcy-0.15
    txt(2.7,ptop-1.05,"candidate tools",fs=8.6,c=GREY); txt(4.0,ptop-1.05,"domain map",fs=8.6,c=GREY)
    box(1.2,cyc,1.1,1.15); txt(1.2,cyc+.2,"input",fs=9.5); txt(1.2,cyc-.2,"data",fs=9.5)
    rows=[("GraphST",cyc+1.37),("BANKSY",cyc),("STAGATE",cyc-1.37)]; pas={"GraphST":.42,"BANKSY":.17,"STAGATE":.63}
    for name,ty in rows:
        box(2.7,ty,1.1,0.7,ec=TOOLC[name],lw=1.5); txt(2.7,ty,name,fs=10,w="bold",c=TOOLC[name])
        arrow((1.75,cyc),(2.15,ty),lw=1.0)
        a=inset(4.0,ty,1.0,0.9); blob(a,hash(name)%999)
        arrow((3.25,ty),(3.5,ty),lw=1.0); arrow((4.5,ty),(4.9,ty),lw=1.0)
    pb=inset(5.8,cyc,1.7,2.5); nm=["GraphST","BANKSY","STAGATE"]; vals=[pas[n] for n in nm]; yp=[2,1,0]
    best=int(np.argmin(vals)); cols=[TOOLC[n] for n in nm]
    pb.barh(yp,vals,height=.55,color=[c if i==best else "#d7dbe0" for i,c in enumerate(cols)],edgecolor=INK,linewidth=.7)
    for i,v in enumerate(vals): pb.text(v+.03,yp[i],f"{v:.2f}",va="center",fontsize=9,fontweight="bold" if i==best else "normal")
    pb.text(vals[best]+.24,yp[best],"★ min",va="center",fontsize=9.5,color=AMBER,fontweight="bold")
    pb.set_yticks(yp); pb.set_yticklabels(nm,fontsize=8.2); pb.set_xlim(0,1.08); pb.set_xticks([0,.5,1.]); pb.tick_params(labelsize=7.4)
    pb.set_title("compute PAS (GT-free)",fontsize=9); pb.set_xlabel("PAS  ↓ lower = more coherent",fontsize=8.2)
    for s in ["top","right"]: pb.spines[s].set_visible(False)
    arrow((6.72,cyc),(6.92,cyc),lw=1.3,c=AMBER)
    box(7.5,cyc,1.16,1.0,fc=TH1,ec=TH1,lw=1.6,al=.15); txt(7.5,cyc+.23,"selected",fs=8.8,c=TH1); txt(7.5,cyc-.19,"BANKSY",fs=10,w="bold",c=TH1)
    txt(4.17,0.4+ph*0.11,"PAS = % spatially-abnormal spots (MENDER)  ·  pick argmin  ·  no labels used",fs=8.6,c=GREY)
    txt(4.17,0.4+ph*0.035,"recovers the oracle tool on 11/12 slices    ·    cross-platform: Visium→GraphST, imaging→BANKSY",fs=9.3,w="bold",c=TH1)

    # ---------- PANEL 2 ----------
    box(11.95,pcy,7.85,ph,fc="#fdfcff",ec=TH2,lw=1.6,r=0.14,z=0)
    txt(8.3,ptop-0.35,"②  Blind calibration + abstain",fs=14.5,w="bold",c=TH2,ha="left")
    txt(8.3,ptop-0.72,"the same GT-free signal tells the agent when to trust / abstain",fs=9.4,it=True,c=GREY,ha="left")
    oy=pcy+1.1; ly=pcy-1.05
    txt(8.5,oy+0.6,"OFFLINE (once)",fs=10.5,w="bold",c=GREY,ha="left")
    box(9.55,oy,1.7,0.8,fc="#eef0f3",ec=GREY,lw=1.1); txt(9.55,oy,"ground truth\n+ blind signal",fs=9)
    tf=inset(11.55,oy,1.35,0.95); xg=np.linspace(0,1,100); tf.plot(xg,np.exp(-((xg-.35)/.18)**2),color=TH2,lw=1.3)
    tf.axvline(.55,color=INK,ls="--",lw=1.1); tf.text(.58,.75,"τ",fontsize=11); tf.set_xticks([]); tf.set_yticks([]); tf.set_title("fit threshold τ",fontsize=8.8)
    for s in tf.spines.values(): s.set_edgecolor(PANEL_EC)
    box(13.7,oy,1.5,0.8,fc=TH2,ec=TH2,lw=1.4,al=.15); txt(13.7,oy+.1,"FREEZE τ",fs=10,w="bold",c=TH2); txt(13.7,oy-.22,"= 0.0226",fs=8.6,c=GREY)
    arrow((10.4,oy),(10.88,oy)); arrow((12.23,oy),(12.95,oy))
    ax.plot([8.4,15.55],[pcy+0.35,pcy+0.35],color=PANEL_EC,lw=.8,ls=":")
    txt(8.5,ly+0.6,"LIVE (every run)",fs=10.5,w="bold",c=TH2,ha="left")
    box(9.55,ly,1.7,0.8); txt(9.55,ly,"blind signal\n(PAS)",fs=9)
    box(11.4,ly,1.55,0.8); txt(11.4,ly,"compare to\nfrozen τ",fs=9)
    for i,(lab,c) in enumerate([("high",GREEN),("med",AMBER),("low",RED)]):
        ax.add_patch(Circle((13.05,ly+0.28-i*0.28),0.085,fc=c,ec="none",zorder=4)); txt(13.2,ly+0.28-i*0.28,lab,fs=8.6,ha="left")
    txt(13.25,ly+0.62,"confidence",fs=9,w="bold")
    box(14.75,ly,1.2,0.8,ec=TH2,lw=1.4,r=0.4); txt(14.75,ly,"ABSTAIN\nif unsure",fs=8.8,w="bold",c=TH2)
    arrow((10.4,ly),(10.62,ly)); arrow((12.18,ly),(12.55,ly)); arrow((13.9,ly),(14.15,ly))
    txt(11.95,0.4+ph*0.11,"cap-only (high→medium)  ·  absent signal → unchanged  ·  GT never in the live path",fs=8.6,c=GREY)
    txt(11.95,0.4+ph*0.035,"ground truth only OFFLINE    ·    reliability AUROC ≈ 0.68    ·    frozen, leakage-free",fs=9.3,w="bold",c=TH2)

    fig.savefig(out,dpi=240); plt.close(fig); print("saved",out)

TEAL,PUR="#0f766e","#5b3f9d"; NAVY,BURG="#1e3a8a","#9d174d"
D="/mnt/f/Resource/Fig1_candidates/"
draw(True, TEAL, PUR,  D+"se-mech2-a-flow-teal.png")
draw(True, NAVY, BURG, D+"se-mech2-b-flow-navy.png")
draw(False,TEAL, PUR,  D+"se-mech2-c-noflow-teal.png")
draw(False,NAVY, BURG, D+"se-mech2-d-noflow-navy.png")
