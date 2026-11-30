@echo off
chcp 65001 > nul
cd /d "%~dp0"
set PY=python
where python > nul 2> nul
if not %errorlevel%==0 set PY=py -3
echo [1/2] 통합 시험을 돌립니다. 저장 파일과 설정은 건드리지 않아요. (1~2분)
%PY% -X utf8 server\tests\integration.py %*
echo.
echo [2/2] 선택지 점검기를 돌립니다. 모든 길을 AI 없이 자동으로 돌려 이상한 선택지를 찾아요. (몇 분, 돈 안 듦)
%PY% -X utf8 server\tests\choice_audit.py
pause
