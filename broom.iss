; Đóng bộ cài bằng Inno Setup, chạy sau dong_goi.bat. Đổi AppVersion cùng với PHIEN_BAN trong cap_nhat.py
[Setup]
AppId=Bokkie.Broom
AppName=Broom
AppVersion=1.0
DefaultDirName={localappdata}\Programs\Broom
PrivilegesRequired=lowest
OutputDir=dist
OutputBaseFilename=Broom-Setup-1.0
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\Broom.exe

[Files]
Source: "dist\Broom.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Broom"; Filename: "{app}\Broom.exe"
Name: "{autodesktop}\Broom"; Filename: "{app}\Broom.exe"

[Run]
Filename: "{app}\Broom.exe"; Flags: postinstall nowait skipifsilent
