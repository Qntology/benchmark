# scripts — Windows PowerShell

모든 실행은 Windows host에서 한다.

## Mind2Web 2 dev 환경

```powershell
pwsh -File scripts/setup_mind2web2.ps1
```

- 클론 위치: `%USERPROFILE%\bench\Mind2Web-2`
- `uv sync`, `uv run patchright install chromium` 수행
- HF dataset `osunlp/Mind2Web-2`는 gated → HF 토큰이 없으면 dev eval script 10개만 사용 가능

## 현재 host 도구

- Python 3.14.6, uv 0.13.15, Node v24.18.0, cargo 1.97.1
- EmbeddingGemma 모델: `C:\Users\HP\bench\models\embeddinggemma-2`
- premium-discount-app (debug): `..\premium-discount\target\debug\premium-discount-app.exe`
