@echo on
REM Use only the flags in p3_microphysics\meson.build, not conda's optimized ones
set "FFLAGS="
set "FORTRANFLAGS="
set "DEBUG_FFLAGS="

REM pyproject.toml turns on the Python module; execld and the data are in the other package
"%PYTHON%" -m pip install . -v --no-build-isolation --no-deps -Csetup-args=-Ddriver=false
if errorlevel 1 exit /b 1
