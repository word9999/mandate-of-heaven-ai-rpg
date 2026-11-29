@echo off
chcp 65001 > nul
cd /d "%~dp0"
echo 통합 시험을 돌립니다. 저장 파일과 설정은 건드리지 않아요. (1~2분)
where python > nul 2> nul
if %errorlevel%==0 (
  python -X utf8 server\tests\integration.py %*
) else (
  py -3 -X utf8 server\tests\integration.py %*
)
pause
