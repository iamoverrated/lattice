#ifndef MyAppVersion
  #define MyAppVersion "0.2.2"
#endif

[Setup]
AppId={{7E8C3B2A-4D5F-4E9B-8C1A-2B3D4E5F6A7B}
AppName=Lattice
AppVersion={#MyAppVersion}
AppPublisher=Reticulum Network
DefaultDirName={autopf}\Lattice
DefaultGroupName=Lattice
DisableProgramGroupPage=yes
LicenseFile=..\..\LICENSE
OutputDir=..\..
OutputBaseFilename=lattice-windows-x64-setup
SetupIconFile=lattice.ico
UninstallDisplayIcon={app}\lattice.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\..\dist\lattice\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Lattice"; Filename: "{app}\lattice.exe"
Name: "{autodesktop}\Lattice"; Filename: "{app}\lattice.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\lattice.exe"; Description: "{cm:LaunchProgram,Lattice}"; Flags: nowait postinstall skipifsilent
