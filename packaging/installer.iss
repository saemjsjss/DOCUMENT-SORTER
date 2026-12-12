; Per-user install: no admin rights, no internet. Re-run a newer setup to update.
#define AppVersion "0.1.0"
[Setup]
AppId={{6C1C8E3B-4E2E-4C55-9B0E-5D3F2A9D7A11}
AppName=Document Sorter
AppVersion={#AppVersion}
AppPublisher=HKLV / Hangeul
DefaultDirName={localappdata}\Programs\DocumentSorter
DefaultGroupName=Document Sorter
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=DocumentSorterSetup
Compression=lzma2/max
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible

[Files]
Source: "..\dist\DocumentSorter\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{userprograms}\Document Sorter"; Filename: "{app}\DocumentSorter.exe"
Name: "{userdesktop}\Document Sorter"; Filename: "{app}\DocumentSorter.exe"

[Run]
Filename: "{app}\DocumentSorter.exe"; Description: "Open Document Sorter"; Flags: nowait postinstall skipifsilent
