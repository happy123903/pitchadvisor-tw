# 安全提交

金鑰只放本機 `local-only/.env` 或雲端後端環境變數；前端 VITE_ 設定僅可放公開內容。

新 checkout 執行 `python scripts/setup_security.py` 安裝固定版本 Gitleaks 及 Git hooks。`pre-commit` 檢查暫存區，`pre-push` 檢查推送提交與所有祖先，缺少掃描器或掃描失敗會阻擋；不要用 --no-verify 略過。

`local-only/`、docs/、tests/、test/、web/tests/ 不納入版本控制。本機環境、快取、憑證及原始資料同樣忽略。README、授權、套件鎖定與部署設定須保留。

ZIP / PPTX 內容會遞迴掃描。`.security-reviewed-media.json` 固定已人工檢視媒體的 SHA-256；新增或改動圖片、PDF、影片須先檢查畫面及中繼資料，再更新清單。自動掃描無法辨識所有個資或隱藏內容。

GitHub Actions 是推送後檢查；推送前依靠本機 hooks 與 GitHub Push protection。憑證曾曝光時須撤銷換發，移除檔案不能使舊金鑰失效。清理歷史也無法移除他人已下載的副本。
