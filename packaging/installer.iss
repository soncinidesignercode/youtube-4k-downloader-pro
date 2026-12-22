; Inno Setup: gera o YouTube4KDownloaderPro-Setup.exe
; Instala em qualquer Windows 10/11 64-bit, sem baixar mais nada.

#define AppName "YouTube 4K Downloader PRO"
#define AppVersion "3.2"
#define AppExe "YouTube4KDownloaderPro.exe"

[Setup]
AppId={{016E27E9-D7DC-4CF8-A888-DAF500B49CDC}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Rodrigo
DefaultDirName={autopf}\YouTube4KDownloaderPro
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=YouTube4KDownloaderPro-Setup
SetupIconFile=app.ico
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\{#AppExe}

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos:"

[Files]
Source: "..\dist\YouTube4KDownloaderPro\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Abrir o {#AppName} agora"; Flags: nowait postinstall skipifsilent
