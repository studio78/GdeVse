@echo off
setlocal enabledelayedexpansion

:: Получаем текущую дату в формате YYYY-MM-DD
for /f "tokens=1-3 delims=." %%a in ('date /t') do (
    set day=%%a
    set month=%%b
    set year=%%c
)

:: Используем PowerShell для вычисления нужных дат
for /f "usebackq tokens=*" %%i in (`powershell -Command "& {(Get-Date).AddDays(-((Get-Date).DayOfWeek.value__ + 6) %% 7).ToString('yyyy-MM-dd')}"`) do set DATE_FROM=%%i
for /f "usebackq tokens=*" %%i in (`powershell -Command "& {(Get-Date).AddDays(6 - ((Get-Date).DayOfWeek.value__ + 6) %% 7).ToString('yyyy-MM-dd')}"`) do set DATE_TO=%%i

:: Формируем имя выходного файла на основе дат
set OUTPUT_FILE=vac%DATE_FROM%_%DATE_TO%.csv

echo Date from: %DATE_FROM%
echo Date to: %DATE_TO%
echo Output file: %OUTPUT_FILE%

:: Активируем виртуальную среду и запускаем программу
call venv\Scripts\activate.bat
python main.py --subdivision "07" --date-from %DATE_FROM% --date-to %DATE_TO% --csv %OUTPUT_FILE%

endlocal
pause