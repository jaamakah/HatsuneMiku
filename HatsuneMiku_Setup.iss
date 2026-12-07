
; HatsuneMiku Windows Installer

#define MyAppName "HatsuneMiku"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "HatsuneMiku"
#define MyAppExeName "HatsuneMiku.exe"
#define MyAppIcon "hatsune_miku.ico"
#define ProjectDir ExtractFileDir(SourcePath)

[Setup]
AppId={{A61B64EA-3677-41DF-AE39-FF6272BFCAD0}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}

DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}

DisableDirPage=yes
DisableProgramGroupPage=yes

PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

UninstallDisplayIcon={app}\{#MyAppIcon}

OutputDir={#ProjectDir}\Output
OutputBaseFilename=HatsuneMiku_Setup

SetupIconFile={#ProjectDir}\{#MyAppIcon}

Compression=lzma
SolidCompression=yes
WizardStyle=modern

Uninstallable=yes
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "arabic"; MessagesFile: "compiler:Languages\Arabic.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Dirs]
Name: "{app}\_internal"

[Files]
Source: "{#ProjectDir}\dist\HatsuneMiku\HatsuneMiku.exe"; DestDir: "{app}"; Flags: ignoreversion

Source: "{#ProjectDir}\dist\HatsuneMiku\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs

Source: "{#ProjectDir}\{#MyAppIcon}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppIcon}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppIcon}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch HatsuneMiku"; Flags: nowait postinstall skipifsilent
