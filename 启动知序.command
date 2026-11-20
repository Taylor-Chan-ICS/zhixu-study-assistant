#!/bin/zsh
cd -- "${0:A:h}" || exit 1
if curl --fail --silent --max-time 2 http://127.0.0.1:8000/api/v1/health >/dev/null 2>&1; then
  echo '知序已在运行，请在浏览器打开 http://127.0.0.1:8000/'
else
  echo '正在启动知序。启动后请在浏览器打开 http://127.0.0.1:8000/'
  echo '关闭此终端窗口会停止服务。'
  sh scripts/run.sh
fi
echo '按回车关闭此窗口。'
read -r
