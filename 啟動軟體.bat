@echo off
echo Installing requirements...
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo Install failed! Please check Python environment.
    pause
    exit /b
)
echo Starting AI Audio Pro...
python app.py
if errorlevel 1 (
    echo Start failed! Check the error messages above.
)
pause
