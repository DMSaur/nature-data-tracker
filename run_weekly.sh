#!/bin/bash
# 每周更新入口：由 macOS 定时任务调用，也可以手动执行。
# 流程：先补未完成的历史抓取，再更新近三周的文章、读全文、核验数据集，最后重建页面数据。
cd "$(dirname "$0")" || exit 1

PYENV_PY="$HOME/.pyenv/versions/3.11.0/bin/python3"
export PATH="$HOME/.nvm/versions/node/v24.14.0/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
export HOME="/Users/dimo"

mkdir -p logs
LOG="logs/launchd-$(date +%Y-%m-%d).log"
echo "---- $(date '+%F %T') 开始 ----" >> "$LOG"
"$PYENV_PY" fetch.py weekly "$@" >> "$LOG" 2>&1
CODE=$?

# 发布：页面与数据推到 GitHub Pages（https://dmsaur.github.io/nature-data-tracker/）
git add -A index.html data export README.md config.py fetch.py tracker run_weekly.sh com.dimo.naturedatatracker.plist .gitignore >> "$LOG" 2>&1
if ! git diff --cached --quiet; then
  git commit -m "每周更新 $(date +%F)" --quiet >> "$LOG" 2>&1
  if git push origin main --quiet >> "$LOG" 2>&1; then
    echo "已推送 GitHub Pages" >> "$LOG"
  else
    echo "GitHub 推送失败（本地页面已更新，下次运行再推）" >> "$LOG"
  fi
else
  echo "数据无变化，跳过推送" >> "$LOG"
fi

echo "---- $(date '+%F %T') 结束，退出码 $CODE ----" >> "$LOG"
exit $CODE
