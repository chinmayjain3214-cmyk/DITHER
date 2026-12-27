Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
!include "..\.cache\web-install.nsh"
!define APPKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\DITHERStudio"
Name "DITHER"
OutFile "..\release\DITHER-1.0.1-Web-Setup-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\DITHER"
RequestExecutionLevel user
SetCompressor /SOLID lzma
ShowInstDetails show
VIProductVersion "1.0.1.0"
VIAddVersionKey "ProductName" "DITHER"
VIAddVersionKey "FileVersion" "1.0.1"
VIAddVersionKey "FileDescription" "DITHER Studio Web Setup"
VIAddVersionKey "LegalCopyright" "DITHER Studio"
!define MUI_ICON "..\assets\dither.ico"
!define MUI_UNICON "..\assets\dither.ico"
!define MUI_WELCOMEPAGE_TITLE "Install DITHER 1.0.1"
!define MUI_WELCOMEPAGE_TEXT "Turn photos, video and live camera feeds into ASCII art.$\r$\n$\r$\nSetup downloads about 190 MB from python.org and PyPI and verifies each file. Allow 1 GB of free space. After setup, DITHER runs offline.$\r$\n$\r$\nThe optional DITHER Camera has a separate installer."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_FUNCTION StartDither
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Function StartDither
  Exec '"$INSTDIR\studio\runtime\pythonw.exe" -B "$INSTDIR\studio\main.py"'
FunctionEnd

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "DITHER requires Windows x64." /SD IDOK
    Abort
  ${EndIf}
  ReadRegStr $0 HKCU "${APPKEY}" "UninstallString"
  StrCmp $0 "" +3
    MessageBox MB_ICONSTOP "Please close DITHER and remove the previous studio in Installed apps first. Settings and DITHER Camera are separate." /SD IDOK
    Abort
FunctionEnd

Section
  IfFileExists "$INSTDIR\studio" occupied
  IfFileExists "$INSTDIR\studio\*.*" occupied
  IfFileExists "$INSTDIR\Uninstall.exe" occupied
  IfFileExists "$INSTDIR\DITHER.exe" occupied
  IfFileExists "$SMPROGRAMS\DITHER.lnk" occupied
  StrLen $0 "$INSTDIR"
  IntCmp $0 100 start start occupied
occupied:
  MessageBox MB_ICONSTOP "Choose a fresh folder with a path of 100 characters or fewer. Remove any previous DITHER Start menu shortcut first." /SD IDOK
  Abort
start:
  SetDetailsPrint textonly
  DetailPrint "Installing the DITHER studio and local models..."
  ClearErrors
  StrCpy $1 10
  !insertmacro Payload
  IfErrors failed
  SetOutPath "$INSTDIR\studio"
  SetDetailsPrint both
  StrCpy $1 11
  DetailPrint "Downloading and checking the Python runtime..."
  nsExec::ExecToLog `"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "$$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $$p=[Environment]::CurrentDirectory; $$z=[IO.Path]::Combine($$p,'python.zip'); (New-Object Net.WebClient).DownloadFile('${PY_URL}',$$z); if ([BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([IO.File]::ReadAllBytes($$z))).Replace('-','') -ne '${PY_SHA}'){exit 2}; Add-Type -AssemblyName System.IO.Compression.FileSystem; [IO.Compression.ZipFile]::ExtractToDirectory($$z,[IO.Path]::Combine($$p,'runtime'))"`
  Pop $0
  Delete "$INSTDIR\studio\python.zip"
  StrCmp $0 "0" +2
    Goto failed
  StrCpy $1 12
  DetailPrint "Installing verified media and graphics libraries..."
  nsExec::ExecToLog '"$INSTDIR\studio\runtime\python.exe" -B -u "$INSTDIR\studio\install_runtime.py"'
  Pop $0
  StrCmp $0 "0" +2
    Goto failed
  StrCpy $1 13
  DetailPrint "Checking the installed application..."
  nsExec::ExecToLog '"$INSTDIR\studio\runtime\python.exe" -B -c "import main, av, cv2, numpy"'
  Pop $0
  StrCmp $0 "0" +2
    Goto failed
  ClearErrors
  StrCpy $1 14
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  IfErrors failed
  StrCpy $1 15
  CreateShortcut "$SMPROGRAMS\DITHER.lnk" "$INSTDIR\studio\runtime\pythonw.exe" '-B "$INSTDIR\studio\main.py"' "$INSTDIR\studio\assets\dither.ico"
  WriteRegStr HKCU "${APPKEY}" "DisplayName" "DITHER"
  WriteRegStr HKCU "${APPKEY}" "DisplayIcon" "$INSTDIR\studio\assets\dither.ico"
  WriteRegStr HKCU "${APPKEY}" "DisplayVersion" "1.0.1"
  WriteRegStr HKCU "${APPKEY}" "Publisher" "DITHER Studio"
  WriteRegStr HKCU "${APPKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  IfErrors registration_failed
  Goto done
registration_failed:
  Delete "$SMPROGRAMS\DITHER.lnk"
  DeleteRegKey HKCU "${APPKEY}"
failed:
  SetErrorLevel $1
  SetOutPath "$INSTDIR"
  Delete "$INSTDIR\Uninstall.exe"
  !include "..\.cache\web-remove.nsh"
  MessageBox MB_ICONSTOP "Setup stopped at step $1. Check the setup details, internet connection, free space and Windows permissions, then try again." /SD IDOK
  Abort
done:
SectionEnd

Section "Uninstall"
  SetOutPath "$TEMP"
  !include "..\.cache\web-remove.nsh"
  Delete "$SMPROGRAMS\DITHER.lnk"
  DeleteRegKey HKCU "${APPKEY}"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
