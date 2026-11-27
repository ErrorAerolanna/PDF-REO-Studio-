#ifndef Mode
#define Mode "full"
#endif
[Setup]
AppId={{6A88E356-947E-4DE9-8E47-49E8DB0D8443}
AppName=PDF REO Studio
AppVersion=0.4.0
AppPublisher=PDF REO Studio
DefaultDirName={localappdata}\Programs\PDF REO Studio
DefaultGroupName=PDF REO Studio
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=output
OutputBaseFilename=PDF_REO_Studio_0.4.0_Setup_x64_{#Mode}
SetupIconFile=..\assets\app.ico
UninstallDisplayIcon={app}\reo-desktop-031.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
[Files]
Source: "..\dist\PDF_REO_Studio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\assets\app.ico"; DestDir: "{app}"; DestName: "reo-desktop-031.ico"; Flags: ignoreversion
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
[Icons]
Name: "{group}\PDF REO Studio"; Filename: "{app}\PDF_REO_Studio.exe"; IconFilename: "{app}\reo-desktop-031.ico"
Name: "{autodesktop}\PDF REO Studio"; Filename: "{app}\PDF_REO_Studio.exe"; Tasks: desktopicon; IconFilename: "{app}\reo-desktop-031.ico"
[Run]
Filename: "{app}\PDF_REO_Studio.exe"; Description: "Open PDF REO Studio"; Flags: nowait postinstall skipifsilent
