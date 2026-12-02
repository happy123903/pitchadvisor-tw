# 球路參謀 PitchAdvisor TW

以中職歷史資料提供配球分析。前端使用 React / Vite，後端使用 FastAPI，模型及公開評估摘要隨專案提供。

## 資料夾

| 路徑 | 內容 |
|---|---|
| api/、src/ | API 與模型程式 |
| web/ | 前端原始碼 |
| artifacts/ | 模型與網站必要的公開 JSON |
| scripts/ | 啟動、建置與維護工具 |
| supabase/ | 資料庫遷移 |
| deliverables/ | 正式簡報、影片及離線包 |
| licenses/ | 資料來源授權，必須保留 |
| local-only/ | 僅限本機的文件、測試、原始資料、環境設定與產出，不提交 |

`.git`、`.venv`、`.tools`、`web/node_modules` 與系統 pytest 快取維持原位。鎖定檔、套件設定、部署設定及 `.env.example` 都是必要檔案。

## 本機啟動

現有環境可在專案根目錄執行：

```powershell
rtk proxy powershell -NoProfile -File scripts/Start-Local.ps1
```

前端：http://127.0.0.1:5173/。停止使用 scripts/Stop-Local.ps1。

新環境需 Python 3.12 與 Node.js：執行 `uv sync --locked`，再執行 `npm --prefix web ci`。將 `.env.example` 複製到 `local-only/.env` 並在本機填寫；雲端依舊使用平台環境變數。

## 檢查與建置

```powershell
rtk proxy .venv/Scripts/python.exe scripts/check_runtime.py
rtk proxy npm.cmd --prefix web run build
rtk proxy python scripts/setup_security.py
rtk proxy python scripts/security_check.py --mode worktree
```

建置結果位於 `local-only/web/dist/`。本機測試保存在 `local-only/tests/` 與 `local-only/web/tests/`，可執行 `python -m pytest` 及 `npm --prefix web test`；公開 CI 使用執行期檢查及前端建置，不依賴本機測試資料夾。

離線包：執行 `python scripts/build_offline_bundle.py`；解壓後以 `scripts/Start-Offline.ps1` 啟動。包內不含 Python 或第三方套件，須先準備執行環境。

## 資料與限制

資料來源：[Rebas Open Data](https://github.com/rebas-tw/rebas.tw-open-data)，授權副本在 licenses/REBas-LICENSE。模型沿用凍結的 week2-sequence-v1；2025 年全體測試球種 log loss 為 1.400057，頻率基準為 1.368926，不能宣稱全面勝出或保證實戰效果。完整公開數據位於 artifacts/public/final_evaluation_public.json。

安全提交方式見 [SECURITY.md](SECURITY.md)。舊計畫、交接、驗收與研究文件皆移至 local-only/，不包含在新 checkout 中。
