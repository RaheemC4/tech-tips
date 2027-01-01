Unicode true
!include "MUI2.nsh"
!include "FileFunc.nsh"
!include "x64.nsh"
Name "Tech Lounge Tweaks"
OutFile "${OUTPUT}"
; Include the actual generated uninstaller in the installer's space calculation.
!uninstfinalize 'copy /Y /B "%1" "${UNINSTALL_COPY}" >NUL' = 0
InstallDir "$LOCALAPPDATA\Programs\TechLoungeTweaks"
InstallDirRegKey HKCU "Software\TechLoungeTweaks" "InstallRoot"
RequestExecutionLevel user
SetCompressor zlib
SetCompressionLevel 6
ShowInstDetails nevershow
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\TechLounge.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Open Tech Lounge Tweaks"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
Var UpdateMode
Var PreviousRoot
Var StatusPath
Var CanCancel
Function ReportProgress
  Pop $R0
  StrCmp $StatusPath "" report_done
  FileOpen $R1 "$StatusPath" w
  FileWrite $R1 $R0
  FileClose $R1
  report_done:
FunctionEnd
Function CheckCancellation
  StrCmp $StatusPath "" cancel_done
  StrCmp $CanCancel "0" cancel_done
  IfFileExists "$StatusPath.cancel" 0 cancel_done
  SetErrorLevel 1223
  Abort
  cancel_done:
FunctionEnd
Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "Tech Lounge Tweaks requires 64-bit Windows." /SD IDOK
    Abort
  ${EndIf}
  ReadEnvStr $0 "TLT_SETUP_ROOT"
  StrCmp $0 "" reject_destination
  StrCmp $INSTDIR $0 accepted_destination
  reject_destination:
    SetErrorLevel 1
    Abort
  accepted_destination:
  SetShellVarContext current
  ReadRegStr $PreviousRoot HKCU "Software\TechLoungeTweaks" "InstallRoot"
  ReadEnvStr $StatusPath "TLT_SETUP_STATUS"
  StrCpy $CanCancel "1"
  ${GetParameters} $0
  ClearErrors
  ${GetOptions} $0 "/UPDATE" $1
  ${IfNot} ${Errors}
    StrCpy $UpdateMode "1"
  ${EndIf}
FunctionEnd
Section "Install"
  Push "0|5"
  Call ReportProgress
  Call CheckCancellation
  ${If} $UpdateMode != "1"
    StrCmp $PreviousRoot "" no_existing_install
    IfFileExists "$PreviousRoot\TechLounge.exe" 0 no_existing_install
    ; Stop the registered tray even when the user chose a different drive.
    ; Only execute the companion from the verified setup payload.
    InitPluginsDir
    File /oname=$PLUGINSDIR\Prepare.exe "${PAYLOAD}\TechLounge.exe"
    ClearErrors
    ExecWait '"$PLUGINSDIR\Prepare.exe" --prepare-install' $0
    IfErrors 0 +2
    StrCpy $0 1
    ${If} $0 != 0
      SetErrorLevel 1
      Abort "Close the app and finish quick actions before installing."
    ${EndIf}
    Sleep 500
    no_existing_install:
  ${EndIf}
  SetOutPath "$INSTDIR\versions\${VERSION}"
  SetOverwrite ifdiff
  ClearErrors
  !include "${FILELIST}"
  ${If} ${Errors}
    SetErrorLevel 1
    Abort "Could not install the app. Close Tech Lounge Tweaks and retry."
  ${EndIf}
  Call CheckCancellation
  StrCpy $CanCancel "0"
  Push "3|90"
  Call ReportProgress
  SetOutPath "$INSTDIR"
  File "${PAYLOAD}\TechLounge.exe"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  ; Publish the version pointer only after complete extraction. Rename is atomic.
  ClearErrors
  FileOpen $0 "$INSTDIR\current.pending" w
  FileWrite $0 "${VERSION}"
  FileClose $0
  ${If} ${Errors}
    SetErrorLevel 1
    Abort "Could not save installation metadata. Current version retained."
  ${EndIf}
  System::Call 'kernel32::MoveFileExW(w "$INSTDIR\current.pending", w "$INSTDIR\current.txt", i 9)i.r0'
  ${If} $0 == 0
    SetErrorLevel 1
    Abort "Could not finish installation. Current version retained."
  ${EndIf}
  WriteRegStr HKCU "Software\TechLoungeTweaks" "InstallRoot" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TechLoungeTweaks" "DisplayName" "Tech Lounge Tweaks"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TechLoungeTweaks" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TechLoungeTweaks" "Publisher" "The Tech Lounge"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TechLoungeTweaks" "DisplayIcon" "$INSTDIR\TechLounge.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TechLoungeTweaks" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TechLoungeTweaks" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TechLoungeTweaks" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TechLoungeTweaks" "NoRepair" 1
  ; Explorer reads static verbs on menu creation. Avoid a system-wide icon cache refresh.
  ; Both desktop actions belong to this installation. Repoint them together on upgrade.
  WriteRegStr HKCU "Software\Classes\DesktopBackground\Shell\TechLounge.ReviewTemp" "MUIVerb" "Clear temporary files"
  WriteRegStr HKCU "Software\Classes\DesktopBackground\Shell\TechLounge.ReviewTemp" "Icon" '"$INSTDIR\TechLounge.exe",0'
  WriteRegStr HKCU "Software\Classes\DesktopBackground\Shell\TechLounge.ReviewTemp\command" "" '"$INSTDIR\TechLounge.exe" --clear-temp'
  WriteRegStr HKCU "Software\Classes\DesktopBackground\Shell\TechLounge.ReviewTemp.Memory" "MUIVerb" "Reduce Memory"
  WriteRegStr HKCU "Software\Classes\DesktopBackground\Shell\TechLounge.ReviewTemp.Memory" "Icon" '"$INSTDIR\TechLounge.exe",0'
  WriteRegStr HKCU "Software\Classes\DesktopBackground\Shell\TechLounge.ReviewTemp.Memory\command" "" '"$INSTDIR\TechLounge.exe" --reduce-memory'
  CreateShortcut "$SMPROGRAMS\Tech Lounge Tweaks.lnk" "$INSTDIR\TechLounge.exe"
  File /oname=Alert.png "..\installer\mark.png"
  WriteRegStr HKCU "Software\Classes\AppUserModelId\TechLounge.Tweaks" "DisplayName" "Tech Lounge Tweaks"
  WriteRegStr HKCU "Software\Classes\AppUserModelId\TechLounge.Tweaks" "IconUri" "$INSTDIR\Alert.png"
  WriteRegStr HKCU "Software\Classes\techloungetweaks" "" "URL:Tech Lounge Tweaks"
  WriteRegStr HKCU "Software\Classes\techloungetweaks" "URL Protocol" ""
  WriteRegStr HKCU "Software\Classes\techloungetweaks\shell\open\command" "" '"$INSTDIR\TechLounge.exe" --driver-toast "%1"'
  Push "4|95"
  Call ReportProgress
  ${If} $UpdateMode == "1"
  ${OrIf} $PreviousRoot != ""
    ExecWait '"$INSTDIR\TechLounge.exe" --install /UPDATE' $0
  ${Else}
    ExecWait '"$INSTDIR\TechLounge.exe" --install' $0
  ${EndIf}
  ${If} $0 != 0
    DetailPrint "Installed. Windows could not register delayed startup. Try running setup again."
    StrCmp $StatusPath "" no_warning_file
    FileOpen $R1 "$StatusPath.warning" w
    FileWrite $R1 "Windows could not register delayed startup. Run setup again to retry."
    FileClose $R1
    no_warning_file:
  ${EndIf}
  ${If} $UpdateMode != "1"
    Exec '"$INSTDIR\TechLounge.exe" --tray'
  ${EndIf}
  Push "4|98"
  Call ReportProgress
SectionEnd
Function un.onInit
  ReadRegStr $0 HKCU "Software\TechLoungeTweaks" "InstallRoot"
  StrCmp $0 $INSTDIR 0 invalid_target
  IfFileExists "$INSTDIR\current.txt" 0 invalid_target
  IfFileExists "$INSTDIR\TechLounge.exe" 0 invalid_target
  IfSilent ready
  InitPluginsDir
  File /oname=$PLUGINSDIR\Remove.exe "${REMOVAL}"
  ClearErrors
  ExecWait '"$PLUGINSDIR\Remove.exe" "$INSTDIR"' $0
  IfErrors invalid_target
  SetErrorLevel $0
  Quit
  invalid_target:
    SetErrorLevel 1
    Abort
  ready:
FunctionEnd
Section "Uninstall"
  SetShellVarContext current
  ExecWait '"$INSTDIR\TechLounge.exe" --uninstall' $0
  ${If} $0 != 0
    SetErrorLevel $0
    Abort "Close the app and approve removal of the DWM check before uninstalling."
  ${EndIf}
  Sleep 500
  Delete "$SMPROGRAMS\Tech Lounge Tweaks.lnk"
  DeleteRegKey HKCU "Software\Classes\techloungetweaks"
  DeleteRegKey HKCU "Software\Classes\DesktopBackground\Shell\TechLounge.ReviewTemp"
  DeleteRegKey HKCU "Software\Classes\DesktopBackground\Shell\TechLounge.ReviewTemp.Memory"
  DeleteRegKey HKCU "Software\Classes\AppUserModelId\TechLounge.Tweaks"
  DeleteRegValue HKCU "Software\TechLoungeTweaks" "DriverNotice"
  DeleteRegValue HKCU "Software\TechLoungeTweaks" "AmdDriverNotice"
  DeleteRegValue HKCU "Software\TechLoungeTweaks" "DriverClick"
  DeleteRegValue HKCU "Software\TechLoungeTweaks" "MemorySetupPending"
  Delete "$INSTDIR\Alert.png"
  ; Remove only the known installation payload; user settings and undo data
  ; outside this directory are intentionally retained.
  RMDir /r "$INSTDIR\versions"
  Delete "$INSTDIR\TechLounge.exe"
  Delete "$INSTDIR\current.txt"
  Delete "$INSTDIR\.techlounge-setup"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TechLoungeTweaks"
  DeleteRegValue HKCU "Software\TechLoungeTweaks" "InstallRoot"
SectionEnd
