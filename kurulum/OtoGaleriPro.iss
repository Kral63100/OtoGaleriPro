; Oto Galeri Pro - Kurulum Sihirbazi (Inno Setup 6)
#define AppName "Oto Galeri Pro"
#define AppVer "2.3.2"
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
UninstallDisplayIcon={app}\OtoGaleriPro_{#AppVer}.ico
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
; Windows 10 (tum surumleri) ve Windows 11. Windows 7/8.1 desteklenmez (Qt 6 icin gereken d3d12.dll yok).
MinVersion=10.0
CloseApplications=yes

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"

[Tasks]
Name: "masaustu"; Description: "Masaüstüne kısayol oluştur"; GroupDescription: "Ek simgeler:"

[Files]
Source: "..\dist\OtoGaleriPro\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; Surume ozel adli simge: Windows simge onbellegi eski resmi gosteremez
Source: "..\assets\galeri.ico"; DestDir: "{app}"; DestName: "OtoGaleriPro_{#AppVer}.ico"; Flags: ignoreversion
Source: "kurulu.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; DestName: "KullanimKilavuzu.txt"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"; IconFilename: "{app}\OtoGaleriPro_{#AppVer}.ico"
Name: "{group}\Kullanım Kılavuzu"; Filename: "{app}\KullanimKilavuzu.txt"
Name: "{group}\{#AppName} Kaldır"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; IconFilename: "{app}\OtoGaleriPro_{#AppVer}.ico"; Tasks: masaustu

[InstallDelete]
; Eski surumlerden kalan kisayol ve simgeleri temizle (yeniden olusturulur)
Type: files; Name: "{autodesktop}\{#AppName}.lnk"
Type: files; Name: "{group}\{#AppName}.lnk"
Type: files; Name: "{app}\OtoGaleriPro_*.ico"

[Run]
; Windows simge onbellegini yenile
Filename: "{sys}\ie4uinit.exe"; Parameters: "-show"; Flags: runhidden nowait skipifdoesntexist
Filename: "{app}\{#AppExe}"; Description: "{#AppName} programını başlat"; Flags: nowait postinstall skipifsilent

; Not: Kaldırma işlemi verileri (%APPDATA%\OtoGaleriPro) ve yedekleri (C:\OtoGaleriYedek) SİLMEZ.
