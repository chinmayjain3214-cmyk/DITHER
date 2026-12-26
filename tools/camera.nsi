Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
Name "DITHER Camera"
OutFile "..\release\DITHER-1.0.0-Camera-x64.exe"
RequestExecutionLevel admin
VIProductVersion "1.0.0.0"
VIAddVersionKey "ProductName" "DITHER Camera"
VIAddVersionKey "FileVersion" "1.0.0"
VIAddVersionKey "FileDescription" "Optional DirectShow source for DITHER"
VIAddVersionKey "LegalCopyright" "DITHER Studio and Unity Capture contributors"
!define MUI_ICON "..\assets\dither.ico"
!define MUI_UNICON "..\assets\dither.ico"
!define MUI_WELCOMEPAGE_TITLE "Install DITHER Camera"
!define MUI_WELCOMEPAGE_TEXT "Add an optional x64 DirectShow source named DITHER Camera. Close camera clients first. This component uses Unity Capture and cannot coexist with another registration of that filter. It does not start your physical camera."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
!define FILTER "Software\Classes\CLSID\{5C2CD55C-92AD-4999-8666-912BD3E70010}\InprocServer32"
!define REMOVE "Software\Microsoft\Windows\CurrentVersion\Uninstall\DITHERCamera64"
Section
  SetRegView 64
  StrCpy $INSTDIR "$PROGRAMFILES64\DITHER Camera"
  ReadRegStr $0 HKLM "${FILTER}" ""
  StrCmp $0 "" fresh
  MessageBox MB_ICONSTOP "The x64 Unity Capture filter is already installed. Remove its existing installation before installing DITHER Camera."
  Abort
fresh:
  SetOutPath "$INSTDIR"
  File "..\.cache\UnityCaptureFilter64.dll"
  File "..\assets\UnityCapture-MIT.txt"
  ${DisableX64FSRedirection}
  ExecWait '"$SYSDIR\regsvr32.exe" /s "$INSTDIR\UnityCaptureFilter64.dll" "/i:UnityCaptureName=DITHER Camera"' $0
  ${EnableX64FSRedirection}
  StrCmp $0 0 success
  MessageBox MB_ICONSTOP "Registration failed. Check Windows administrator permissions and installation policy."
  Abort
success:
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKLM "${REMOVE}" "DisplayName" "DITHER Camera (x64)"
  WriteRegStr HKLM "${REMOVE}" "DisplayVersion" "1.0.0"
  WriteRegStr HKLM "${REMOVE}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
SectionEnd
Section "Uninstall"
  SetRegView 64
  StrCpy $INSTDIR "$PROGRAMFILES64\DITHER Camera"
  ReadRegStr $0 HKLM "${FILTER}" ""
  StrCmp $0 "$INSTDIR\UnityCaptureFilter64.dll" 0 cleanup
  ${DisableX64FSRedirection}
  ExecWait '"$SYSDIR\regsvr32.exe" /s /u "$INSTDIR\UnityCaptureFilter64.dll"' $0
  ${EnableX64FSRedirection}
  StrCmp $0 0 cleanup
  MessageBox MB_ICONSTOP "Close virtual camera clients and retry removal."
  Abort
cleanup:
  Delete "$INSTDIR\UnityCaptureFilter64.dll"
  Delete "$INSTDIR\UnityCapture-MIT.txt"
  Delete "$INSTDIR\Uninstall.exe"
  DeleteRegKey HKLM "${REMOVE}"
  RMDir "$INSTDIR"
SectionEnd
