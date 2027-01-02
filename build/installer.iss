; 鸽的桌宠 Windows 安装包（Inno Setup 6）
#define MyAppName "鸽的桌宠"
#define MyAppVersion "2.0.0"
#define MyAppExeName "33pet.exe"

[Setup]
AppId={{7E5B1C2A-33A1-4F4E-9C1E-33A1B2C3D4E5}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=KiKiaaaaaa
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
OutputDir=..\dist\installer
OutputBaseFilename=33pet-setup
SetupIconFile=..\assets\pet33.ico
Compression=lzma
SolidCompression=yes
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式 / Create desktop shortcut"; GroupDescription: "附加任务 / Additional tasks:"

[Files]
Source: "..\dist\33pet.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "运行 {#MyAppName} / Run {#MyAppName}"; Flags: nowait postinstall skipifsilent
