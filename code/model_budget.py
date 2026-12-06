"""outlib 2.4 모델 구조 확정용 파라미터 수 / 연산량 / 학습예산 산출.
CPU 실측 처리량을 재고, GPU 가속비는 보수적 하한만 적용해 범위로 보고한다."""
import time, json, sys
import torch, torch.nn as nn

torch.manual_seed(0)
torch.set_num_threads(2)


class SpectrumCNN(nn.Module):
    def __init__(self, n_bins, n_classes, widths=(32, 64, 128), fc=256, p_drop=0.3):
        super().__init__()
        blocks, c_in = [], 1
        for c in widths:
            blocks += [nn.Conv1d(c_in, c, kernel_size=7, padding=3),
                       nn.BatchNorm1d(c), nn.ReLU(),
                       nn.Conv1d(c, c, kernel_size=7, padding=3),
                       nn.BatchNorm1d(c), nn.ReLU(),
                       nn.MaxPool1d(2)]
            c_in = c
        self.features = nn.Sequential(*blocks)
        self.pool = nn.AdaptiveAvgPool1d(1)
        self.head = nn.Sequential(nn.Flatten(), nn.Linear(c_in, fc), nn.ReLU(),
                                  nn.Dropout(p_drop))
        self.classifier = nn.Linear(fc, n_classes)

    def embed(self, x):                      # Mahalanobis / kNN 용 특징공간
        return self.head(self.pool(self.features(x)))

    def forward(self, x):                    # MSP / Energy / ODIN 용 로짓
        return self.classifier(self.embed(x))


def count_params(m):
    return sum(p.numel() for p in m.parameters() if p.requires_grad)


def bench(n_bins, n_classes, batch=16, iters=4):
    m = SpectrumCNN(n_bins, n_classes)
    opt = torch.optim.AdamW(m.parameters(), lr=1e-3)
    lossf = nn.CrossEntropyLoss()
    x = torch.randn(batch, 1, n_bins)
    y = torch.randint(0, n_classes, (batch,))
    m.train()
    for _ in range(2):                       # warmup
        opt.zero_grad(); lossf(m(x), y).backward(); opt.step()
    t0 = time.perf_counter()
    for _ in range(iters):
        opt.zero_grad(); lossf(m(x), y).backward(); opt.step()
    dt = (time.perf_counter() - t0) / iters
    return count_params(m), dt


# 코퍼스 실측값
N_TRAIN_SPECTRA = 473140      # 라벨 보유 스펙트럼
N_FOLDS = 42                  # 과-분리 LOGO (분리주 >= 5)
GRID = 4                      # binning 2 x 정규화 2
EPOCHS = 30
BATCH = 256

rows = []
for n_bins, label in [(6000, "3 Da bins, m/z 2000-20000"),
                      (18000, "1 Da bins, m/z 2000-20000")]:
    MB = 16
    p, dt = bench(n_bins, 400, batch=MB)
    dt_per_sample = dt / MB                       # 샘플당 비용으로 환산
    cpu_epoch_h = dt_per_sample * N_TRAIN_SPECTRA / 3600
    rows.append({"bins": n_bins, "label": label, "params": p,
                 "cpu_s_per_sample": round(dt/16, 6),
                 "cpu_h_per_epoch": round(cpu_epoch_h, 2)})

print("%-30s %12s %16s %16s" % ("구성", "파라미터", "CPU s/sample", "CPU h/epoch"))
for r in rows:
    print("%-30s %12s %16.5f %16.2f" % (r["label"], f"{r['params']:,}",
                                        r["cpu_s_per_sample"], r["cpu_h_per_epoch"]))

print("\n=== 학습 예산 추정 (GPU 가속비 범위 적용) ===")
print("컨테이너 CPU 2코어 실측 기준. RTX 3090 가속비는 보수적으로 20x~60x로 범위 제시.")
for r in rows:
    for accel in (20, 60):
        gpu_epoch_min = r["cpu_h_per_epoch"] * 60 / accel
        per_fold_h = gpu_epoch_min * EPOCHS / 60
        total_h = per_fold_h * N_FOLDS * GRID
        print("  %-26s accel %2dx | fold당 %6.2f h | 42 fold x 격자4 = %7.1f h (%.1f일)"
              % (r["label"][:26], accel, per_fold_h, total_h, total_h / 24))

json.dump(rows, open(sys.argv[1], "w"), ensure_ascii=False, indent=1)
