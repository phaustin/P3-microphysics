@echo on
REM Use only the flags in p3_microphysics\meson.build, not conda's optimized ones
set "FFLAGS="
set "FORTRANFLAGS="
set "DEBUG_FFLAGS="

meson setup builddir --prefix="%LIBRARY_PREFIX%"
if errorlevel 1 exit /b 1
meson compile -C builddir -v
if errorlevel 1 exit /b 1
meson install -C builddir
if errorlevel 1 exit /b 1

for %%A in (activate deactivate) do (
  if not exist "%PREFIX%\etc\conda\%%A.d" mkdir "%PREFIX%\etc\conda\%%A.d"
  copy "recipe\%%A.bat" "%PREFIX%\etc\conda\%%A.d\p3-microphysics.bat" || exit /b 1
  copy "recipe\%%A.ps1" "%PREFIX%\etc\conda\%%A.d\p3-microphysics.ps1" || exit /b 1
)
