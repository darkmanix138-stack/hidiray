; HidiRay Windows Setup Installer (NSIS Modern UI 2)
!include "MUI2.nsh"

!define APP_NAME "HidiRay"
!define APP_VERSION "2.5.0"
!define APP_PUBLISHER "DarkManix"
!define APP_EXE "HidiRay.exe"
!define APP_REGKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}"
!define STARTUP_REGKEY "Software\Microsoft\Windows\CurrentVersion\Run"

Name "${APP_NAME} ${APP_VERSION}"
OutFile "..\dist\HidiRay-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\${APP_NAME}"
InstallDirRegKey HKCU "Software\${APP_NAME}" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma
Unicode True

; Modern UI Settings
!define MUI_ICON "..\data\hidiray.ico"
!define MUI_UNICON "..\data\hidiray.ico"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\${APP_EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "Launch ${APP_NAME}"

; Installer Pages
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

; Uninstaller Pages
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

; Languages
!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "Farsi"

Section "HidiRay App + Iran Geo Rules (Required)" SecMain
  SectionIn RO
  SetOutPath "$INSTDIR"

  ; Close any running HidiRay + its child core tree + any orphaned HidiRay xray/sing-box cores
  nsExec::ExecToLog 'taskkill /F /T /IM HidiRay.exe'
  nsExec::ExecToLog 'powershell -NoProfile -WindowStyle Hidden -Command "Get-CimInstance Win32_Process | Where-Object { $$_.ExecutablePath -like \"*\\HidiRay\\data\\cores\\*\" } | ForEach-Object { Stop-Process -Id $$_.ProcessId -Force -ErrorAction SilentlyContinue }"'

  ; Clean old extracted runtime before installing fast --onedir build (instant launch, lower RAM)
  RMDir /r "$INSTDIR\_internal"
  File /r "..\dist\HidiRay-Fast\*.*"
  File "..\data\hidiray.ico"

  ; Install verified Iran geoip.dat & geosite.dat so Xray works out-of-the-box with zero EOF errors
  SetOutPath "$LOCALAPPDATA\HidiRay\data\assets"
  File "..\data\assets\geoip.dat"
  File "..\data\assets\geosite.dat"
  SetOutPath "$LOCALAPPDATA\HidiRay\data\cores"
  File "..\data\assets\geoip.dat"
  File "..\data\assets\geosite.dat"
  File /nonfatal "..\data\cores\aether.exe"
  SetOutPath "$LOCALAPPDATA\HidiRay\data\cores\pt"
  File /nonfatal "..\data\cores\pt\psiphon-tunnel-core.exe"
  File /nonfatal "..\data\cores\pt\psiphon-servers.txt"
  File /nonfatal "..\data\cores\pt\servers.dat"

  ; Repair any legacy admin-locked Aether TOML permissions from older TUN runs
  nsExec::ExecToLog 'icacls "$LOCALAPPDATA\HidiRay\data\runtime\builtin\aether" /reset /T /C /Q'

  SetOutPath "$INSTDIR"

  ; Save install dir & register in Windows Add/Remove Programs
  WriteRegStr HKCU "Software\${APP_NAME}" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "${APP_REGKEY}" "DisplayName" "${APP_NAME}"
  WriteRegStr HKCU "${APP_REGKEY}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "${APP_REGKEY}" "Publisher" "${APP_PUBLISHER}"
  WriteRegStr HKCU "${APP_REGKEY}" "DisplayIcon" "$INSTDIR\hidiray.ico"
  WriteRegStr HKCU "${APP_REGKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${APP_REGKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${APP_REGKEY}" "NoRepair" 1

  ; Start Menu & Desktop Shortcuts
  CreateDirectory "$SMPROGRAMS\${APP_NAME}"
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\hidiray.ico"
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\Uninstall ${APP_NAME}.lnk" "$INSTDIR\Uninstall.exe" "" "$INSTDIR\hidiray.ico"
  CreateShortcut "$DESKTOP\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\hidiray.ico"

  WriteUninstaller "$INSTDIR\Uninstall.exe"
SectionEnd

Section "Start HidiRay automatically with Windows" SecStartup
  WriteRegStr HKCU "${STARTUP_REGKEY}" "${APP_NAME}" '"$INSTDIR\${APP_EXE}"'
SectionEnd

Section "Uninstall"
  nsExec::ExecToLog 'taskkill /F /T /IM HidiRay.exe'
  Delete "$INSTDIR\${APP_EXE}"
  Delete "$INSTDIR\hidiray.ico"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir /r "$INSTDIR\_internal"
  RMDir "$INSTDIR"

  Delete "$DESKTOP\${APP_NAME}.lnk"
  Delete "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk"
  Delete "$SMPROGRAMS\${APP_NAME}\Uninstall ${APP_NAME}.lnk"
  RMDir "$SMPROGRAMS\${APP_NAME}"

  DeleteRegValue HKCU "${STARTUP_REGKEY}" "${APP_NAME}"
  DeleteRegKey HKCU "${APP_REGKEY}"
  DeleteRegKey HKCU "Software\${APP_NAME}"
SectionEnd
