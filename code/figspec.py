"""그림 출력 경로의 단일 출처. 스크립트에 파일명을 하드코딩하지 않는다."""
import json, pathlib
_R = pathlib.Path(__file__).resolve().parent.parent
_S = json.loads((_R / "results/figures.json").read_text(encoding="utf-8"))

def out(fig_id):
    """figures.json의 id로 (pdf경로, png경로)를 돌려준다."""
    for f in _S["figures"]:
        if f["id"] == fig_id:
            base = _R / "figure" / f["stem"]
            return str(base) + ".pdf", str(base) + ".png"
    raise KeyError(f"figures.json에 {fig_id} 없음")
