; CS2-Landlord 安装包脚本（Inno Setup 6）
; 由 GitHub Actions 调用：
;   ISCC.exe /DMyAppVersion=3.0.0 /DPayloadDir=<payload 目录> /DOutputDir=<dist 目录> installer\CS2-Landlord.iss
#ifndef MyAppVersion
  #define MyAppVersion "3.0.0"
#endif
#ifndef PayloadDir
  #define PayloadDir "..\build\payload"
#endif
#ifndef OutputDir
  #define OutputDir "..\dist"
#endif

#define MyAppName "CS2-Landlord 饰品租赁收益计算器"
#define MyAppPublisher "ZEYUpanda"
#define MyAppURL "https://github.com/ZEYUpanda/CS2-Landlord"
#define MyAppExeName "一键启动.bat"

[Setup]
AppId={{7C4E2B9A-5D3F-4A61-9E8B-2F6C1D0A7B45}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} v{#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/issues
DefaultDirName={autopf}\CS2-Landlord
DefaultGroupName=CS2-Landlord
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#OutputDir}
OutputBaseFilename=CS2-Landlord-Setup-v{#MyAppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
UninstallDisplayIcon={app}\python\python.exe
ShowLanguageDialog=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional tasks:"; Flags: unchecked
Name: "runconfig"; Description: "Open first-time API Token setup after install"; GroupDescription: "Additional tasks:"

[Files]
Source: "{#PayloadDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\CS2-Landlord 计算器"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Comment: "启动本地服务并打开租赁收益计算器"
Name: "{autoprograms}\CS2-Landlord 首次配置 (填写 Token)"; Filename: "{app}\首次配置-Windows.bat"; WorkingDir: "{app}"
Name: "{autoprograms}\CS2-Landlord 部署说明"; Filename: "{app}\部署说明（必读）.txt"
Name: "{autodesktop}\CS2-Landlord 计算器"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\首次配置-Windows.bat"; WorkingDir: "{app}"; Description: "填写我的 CSQAQ API Token（首次使用）"; Flags: postinstall shellexec skipifsilent nowait; Tasks: runconfig

[UninstallDelete]
; 用户数据（.csqaq_token / warehouse.json / auto_update.log / .runtime）不自动删除，便于重装后保留仓库与配置；
; 如需彻底清理，请在卸载前手动删除安装目录。
Type: filesandordirs; Name: "{app}\__pycache__"
