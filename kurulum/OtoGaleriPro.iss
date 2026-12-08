; Oto Galeri Pro - Kurulum Sihirbazi (Inno Setup 6)
#define AppName "Oto Galeri Pro"
#define AppVer "2.1"
#define AppExe "OtoGaleriPro.exe"

[Setup]
AppId={{6B1E3C52-8F4A-4D7B-9C21-0A7E5D3F9B11}
AppName={#AppName}
AppVersion={#AppVer}
AppVerName={#AppName} {#AppVer}
AppPublisher=Oto Galeri Pro
DefaultDirName={autopf}\OtoGaleriPro
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir=..\Kurulum
OutputBaseFilename=OtoGaleriPro_Kurulum_{#AppVer}
SetupIconFile=..\assets\galeri.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
CloseApplications=yes

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"

[Tasks]
Name: "masaustu"; Description: "Masaüstüne kısayol oluştur"; GroupDescription: "Ek simgeler:"

[Files]
Source: "..\dist\OtoGaleriPro\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "kurulu.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; DestName: "KullanimKilavuzu.txt"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\Kullanım Kılavuzu"; Filename: "{app}\KullanimKilavuzu.txt"
Name: "{group}\{#AppName} Kaldır"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: masaustu

[Run]
Filename: "{app}\{#AppExe}"; Description: "{#AppName} programını başlat"; Flags: nowait postinstall skipifsilent

; Not: Kaldırma işlemi verileri (%APPDATA%\OtoGaleriPro) ve yedekleri (C:\OtoGaleriYedek) SİLMEZ.
