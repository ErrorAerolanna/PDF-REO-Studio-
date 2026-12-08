#ifndef Mode
#define Mode "full"
#endif
[Setup]
AppId={{6A88E356-947E-4DE9-8E47-49E8DB0D8443}
AppName=PDF REO Studio
AppVersion=0.5.1
AppPublisher=PDF REO Studio
DefaultDirName={localappdata}\Programs\PDF REO Studio
DefaultGroupName=PDF REO Studio
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=output
OutputBaseFilename=PDF_REO_Studio_0.5.1_Setup_x64_{#Mode}
SetupIconFile=..\assets\app.ico
UninstallDisplayIcon={app}\reo-desktop-031.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
ChangesAssociations=yes
[Files]
Source: "..\dist\PDF_REO_Studio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\assets\app.ico"; DestDir: "{app}"; DestName: "reo-desktop-031.ico"; Flags: ignoreversion
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
Name: "pdfassoc"; Description: "Add PDF REO Studio to 'Open with' and right-click menu for .pdf files"; Flags: checkedonce
[Registry]
Root: HKCU; Subkey: "Software\Classes\PDFREOStudio.PDF"; ValueType: string; ValueName: ""; ValueData: "PDF Document (PDF REO Studio)"; Flags: uninsdeletekey; Tasks: pdfassoc
Root: HKCU; Subkey: "Software\Classes\PDFREOStudio.PDF\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\reo-desktop-031.ico,0"; Tasks: pdfassoc
Root: HKCU; Subkey: "Software\Classes\PDFREOStudio.PDF\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\PDF_REO_Studio.exe"" ""%1"""; Tasks: pdfassoc
Root: HKCU; Subkey: "Software\Classes\.pdf\OpenWithProgids"; ValueType: string; ValueName: "PDFREOStudio.PDF"; ValueData: ""; Flags: uninsdeletevalue; Tasks: pdfassoc
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.pdf\shell\PDFREOStudio"; ValueType: string; ValueName: ""; ValueData: "เปิดด้วย PDF REO Studio"; Flags: uninsdeletekey; Tasks: pdfassoc
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.pdf\shell\PDFREOStudio"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\reo-desktop-031.ico"; Tasks: pdfassoc
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.pdf\shell\PDFREOStudio\command"; ValueType: string; ValueName: ""; ValueData: """{app}\PDF_REO_Studio.exe"" ""%1"""; Tasks: pdfassoc
[Icons]
Name: "{group}\PDF REO Studio"; Filename: "{app}\PDF_REO_Studio.exe"; IconFilename: "{app}\reo-desktop-031.ico"
Name: "{autodesktop}\PDF REO Studio"; Filename: "{app}\PDF_REO_Studio.exe"; Tasks: desktopicon; IconFilename: "{app}\reo-desktop-031.ico"
[Run]
Filename: "{app}\PDF_REO_Studio.exe"; Description: "Open PDF REO Studio"; Flags: nowait postinstall skipifsilent
