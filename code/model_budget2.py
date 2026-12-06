import time, json, sys
import torch, torch.nn as nn
torch.manual_seed(0); torch.set_num_threads(2)

class SpectrumCNN(nn.Module):
    """스템에서 시퀀스를 즉시 축소한 뒤 블록을 쌓는다."""
    def __init__(self, n_bins, n_classes, stem_stride=4, widths=(32,64,128), fc=256, p=0.3):
        super().__init__()
        self.stem = nn.Sequential(nn.Conv1d(1,32,kernel_size=9,stride=stem_stride,padding=4),
                                  nn.BatchNorm1d(32), nn.ReLU())
        blocks=[]; c_in=32
        for c in widths:
            blocks += [nn.Conv1d(c_in,c,5,padding=2), nn.BatchNorm1d(c), nn.ReLU(),
                       nn.MaxPool1d(2)]
            c_in=c
        self.features=nn.Sequential(*blocks); self.pool=nn.AdaptiveAvgPool1d(1)
        self.head=nn.Sequential(nn.Flatten(), nn.Linear(c_in,fc), nn.ReLU(), nn.Dropout(p))
        self.classifier=nn.Linear(fc,n_classes)
    def embed(self,x): return self.head(self.pool(self.features(self.stem(x))))
    def forward(self,x): return self.classifier(self.embed(x))

def bench(n_bins,n_classes,stem_stride,batch=16,iters=4):
    m=SpectrumCNN(n_bins,n_classes,stem_stride)
    opt=torch.optim.AdamW(m.parameters(),lr=1e-3); lf=nn.CrossEntropyLoss()
    x=torch.randn(batch,1,n_bins); y=torch.randint(0,n_classes,(batch,))
    m.train()
    for _ in range(2): opt.zero_grad(); lf(m(x),y).backward(); opt.step()
    t0=time.perf_counter()
    for _ in range(iters): opt.zero_grad(); lf(m(x),y).backward(); opt.step()
    return sum(p.numel() for p in m.parameters()), (time.perf_counter()-t0)/iters/batch

N_FULL=473140; N_FOLDS=42; EPOCHS=30
print("%-34s %10s %14s %13s" % ("구성","파라미터","CPU s/sample","CPU h/epoch(전량)"))
rows=[]
for bins,ss,lab in [(6000,4,"3 Da / stem stride 4"),(6000,8,"3 Da / stem stride 8"),
                    (18000,8,"1 Da / stem stride 8")]:
    p,dps=bench(bins,400,ss)
    h=dps*N_FULL/3600
    rows.append({"label":lab,"bins":bins,"stride":ss,"params":p,"s_per_sample":dps,"h_epoch_full":h})
    print("%-34s %10s %14.5f %13.2f" % (lab,f"{p:,}",dps,h))

print("\n=== 가용 예산 탐색 (RTX 3090 가속 20x 보수 가정) ===")
print("  학습 표본 축소 + 격자 축소 조합")
for r in rows:
    for n_sub,subl in [(473140,"전량"),(150000,"분리주층화 150k"),(80000,"분리주층화 80k")]:
        ep_min = r["h_epoch_full"]*(n_sub/N_FULL)*60/20
        fold_h = ep_min*EPOCHS/60
        full_grid = fold_h*N_FOLDS*4
        reduced   = fold_h*(N_FOLDS + 8*3)      # 주결과 42 + 격자는 8 fold에만
        print("  %-24s %-18s fold %5.2f h | 전체격자 %6.1f일 | 축소격자 %5.1f일"
              % (r["label"][:24], subl, fold_h, full_grid/24, reduced/24))
json.dump(rows,open(sys.argv[1],"w"),ensure_ascii=False,indent=1)
