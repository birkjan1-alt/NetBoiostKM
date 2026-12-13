#define AppName "NetGuard"
#define AppVersion GetEnv("APP_VERSION")

[Setup]
AppId={{B7C1D1F4-6C0E-4D0B-9A58-5E6F2B7A9C11}
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
OutputDir=..\installer_out
OutputBaseFilename=NetGuard-Setup
Compression=lzma
SolidCompression=yes
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\NetGuard.exe

[Tasks]
Name: "autostart"; Description: "Uruchamiaj NetGuard razem z Windows"; Flags: checkedonce
Name: "desktopicon"; Description: "Utwórz skrót na pulpicie"; Flags: unchecked

[Files]
Source: "..\dist\NetGuard.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\NetGuard"; Filename: "{app}\NetGuard.exe"
Name: "{autodesktop}\NetGuard"; Filename: "{app}\NetGuard.exe"; Tasks: desktopicon
Name: "{userstartup}\NetGuard"; Filename: "{app}\NetGuard.exe"; Tasks: autostart

[Run]
Filename: "{app}\NetGuard.exe"; Description: "Uruchom NetGuard"; Flags: nowait postinstall skipifsilent
