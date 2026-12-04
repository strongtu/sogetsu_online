@echo off

call build.bat

if %ERRORLEVEL% neq 0 (
  echo "build error, check your code"
  exit /b 1
)

echo "deploying..."
scp -r "site\." ubuntu@sogetsu.online:cdn/
if %ERRORLEVEL% neq 0 exit /b %ERRORLEVEL%
