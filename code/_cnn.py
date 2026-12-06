import time, json, sys
import torch, torch.nn as nn
torch.manual_seed(0); torch.set_num_threads(2)

class SpectrumCNN(nn.Module):
    """§2.4 분류기. stem 은 **단위 stride** 가 기본값이다 — 3 Da 격자에서
    중위 FWHM 8.13 Da 당 2.4 표본을 남기기 위한 측정 근거가 본문에 있다.
    stride 4 는 12 Da 간격이 되어 중위 봉우리에 1 표본도 못 둔다."""
    def __init__(self, n_bins, n_classes, stem_stride=1, widths=(32,64,128), fc=256, p=0.3):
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
