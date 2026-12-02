; Windows installer for the downloadable app (Inno Setup 6). Run through desktop/build.py,
; which passes /DAppVersion. Installs for this user only, so no administrator is needed.
; Your data is not in the app's folder (it is in %APPDATA%\Fiop), so installing a new
; version over an old one, or removing the app, never touches it.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6E0F5B7A-3C2D-4A8B-9F1E-2D7C4B5A9E10}
AppName=Fiop
AppVersion={#AppVersion}
AppVerName=Fiop {#AppVersion}
AppPublisher=Fiop (open source)
AppPublisherURL=https://github.com/GidonPeeper/FIOP
AppSupportURL=https://github.com/GidonPeeper/FIOP/blob/main/TROUBLESHOOTING.md
DefaultDirName={localappdata}\Programs\Fiop
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=dist
OutputBaseFilename=Fiop-Windows-Setup
SetupIconFile=Fiop.ico
UninstallDisplayIcon={app}\Fiop.exe
UninstallDisplayName=Fiop
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "Put Fiop on the desktop"

[Files]
Source: "dist\Fiop\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[InstallDelete]
; files of the previous version that this one no longer has
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\Fiop"; Filename: "{app}\Fiop.exe"
Name: "{autodesktop}\Fiop"; Filename: "{app}\Fiop.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Fiop.exe"; Description: "Open Fiop now"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/IM Fiop.exe /F"; Flags: runhidden; RunOnceId: "StopFiop"
