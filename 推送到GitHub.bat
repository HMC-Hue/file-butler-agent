@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ==========================================================
echo   推送「文件管家」源码到 GitHub
echo   仓库：https://github.com/HMC-Hue/file-butler-agent
echo ==========================================================
echo.
echo 如果弹出 GitHub 登录窗口，请点 “Sign in with your browser”，
echo 在浏览器里授权即可，密码不会经过任何第三方。
echo.

git push -u origin main

if %errorlevel%==0 (
    echo.
    echo [成功] 代码已经推上去了，去 GitHub 页面刷新就能看到。
    echo        记得在仓库里点 “Releases” 或 “Tags” 查看三轮提交。
) else (
    echo.
    echo [失败] 常见原因：
    echo   1. 没有登录 GitHub —— 重新运行本脚本，按弹窗登录
    echo   2. 分支不叫 main —— 运行 git branch 查看当前分支名
    echo   3. 网络问题 —— 挂代理或换网络再试
)

echo.
pause
