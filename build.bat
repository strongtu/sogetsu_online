@echo off

chcp 65001

if not exist dist mkdir dist
robocopy site dist /MIR /NFL /NDL /NJH /NJS /NP
if errorlevel 8 (
  echo "build error, check your code"
  exit /b 1
)

echo "build success"
exit /b 0
