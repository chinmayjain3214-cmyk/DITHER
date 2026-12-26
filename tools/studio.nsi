Unicode true
!include "MUI2.nsh"
Name "DITHER"
OutFile "..\release\DITHER-1.0.0-Setup-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\DITHER"
InstallDirRegKey HKCU "Software\DITHER Studio" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma
VIProductVersion "1.0.0.0"
VIAddVersionKey "ProductName" "DITHER"
VIAddVersionKey "FileVersion" "1.0.0"
VIAddVersionKey "FileDescription" "DITHER Studio Setup"
VIAddVersionKey "LegalCopyright" "DITHER Studio"
!define MUI_ICON "..\assets\dither.ico"
!define MUI_UNICON "..\assets\dither.ico"
!define MUI_WELCOMEPAGE_TITLE "Install DITHER"
!define MUI_WELCOMEPAGE_TEXT "Local ASCII art studio for Windows x64.$\r$\n$\r$\nThe optional DITHER Camera component has a separate installer. Close DITHER before upgrading."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\DITHER.exe"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
Section
  SetOutPath "$INSTDIR"
  File /r "..\dist-v1\DITHER\*.*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\DITHER.lnk" "$INSTDIR\DITHER.exe"
  WriteRegStr HKCU "Software\DITHER Studio" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\DITHERStudio" "DisplayName" "DITHER"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\DITHERStudio" "DisplayIcon" "$INSTDIR\DITHER.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\DITHERStudio" "DisplayVersion" "1.0.0"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\DITHERStudio" "Publisher" "DITHER Studio"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\DITHERStudio" "UninstallString" '"$INSTDIR\Uninstall.exe"'
SectionEnd
Section "Uninstall"
  !include "..\.cache\manifest.nsh"
  Delete "$SMPROGRAMS\DITHER.lnk"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\DITHERStudio"
  DeleteRegKey HKCU "Software\DITHER Studio"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
