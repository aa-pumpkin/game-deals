; Inno Setup script for the Windows installer: ISCC /DVersion=1.0.0 packaging\windows.iss
#ifndef Version
  #define Version "0.0.0"
#endif

[Setup]
AppId={{7B0E6C52-4E0B-4C2E-9F3A-2D6B1C9E8A41}
AppName=Game Deals
AppVersion={#Version}
AppVerName=Game Deals {#Version}
AppPublisher=pumpkin_aa
AppPublisherURL=https://github.com/aa-pumpkin/game-deals
AppSupportURL=https://github.com/aa-pumpkin/game-deals/issues
DefaultDirName={autopf}\Game Deals
DefaultGroupName=Game Deals
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=GameDeals-windows-x64-setup
SetupIconFile=game-deals.ico
UninstallDisplayIcon={app}\GameDeals.exe
LicenseFile=..\LICENSE
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"

[CustomMessages]
en.Background=Check for new giveaways and sales in the background (hourly and at login)
ru.Background=Проверять новые раздачи и скидки в фоне (раз в час и при входе в систему)

[Tasks]
Name: "background"; Description: "{cm:Background}"
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[Files]
Source: "..\dist\GameDeals\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[InstallDelete]
; old files of a previous version
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
; AppUserModelID lets notifications show up under the app's own name and icon
Name: "{autoprograms}\Game Deals"; Filename: "{app}\GameDeals.exe"; AppUserModelID: "dev.pumpkin.GameDeals"
Name: "{autodesktop}\Game Deals"; Filename: "{app}\GameDeals.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\GameDeals.exe"; Parameters: "--background on"; Tasks: background; Flags: runhidden waituntilterminated
Filename: "{app}\GameDeals.exe"; Description: "{cm:LaunchProgram,Game Deals}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\GameDeals.exe"; Parameters: "--background off"; Flags: runhidden waituntilterminated; RunOnceId: "BackgroundOff"
