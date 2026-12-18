; WorkIt Auto Apply's Windows installer (P10 of docs/windows_desktop.md, KAN-929), compiled by Inno Setup 6.
; scripts/build_windows.py runs ISCC with every /D value below; never by hand.
;
; A per-user install: no administrator prompt, as a student on a school laptop often has none. The app goes into
; %LOCALAPPDATA%\Programs\WorkIt Auto Apply. Its data folder is %LOCALAPPDATA%\WorkIt Auto Apply (home.APP_FOLDER),
; which neither the install nor the uninstall touches: Remove All My Data in the app deletes it.

#ifndef AppVersion
  #error Run scripts/build_windows.py: it passes AppVersion, BuildNumber, Commit, AppFolder and the rest.
#endif

#define AppName "WorkIt Auto Apply"
#define Program "WorkIt Auto Apply.exe"
#define Scheme "workit-auto-apply"
; apply.plain.extension.HOST_NAME: the plain Workers' host, whose key the app writes under HKCU at a Worker's start.
#define WorkerHost "com.workit.apply_worker"

[Setup]
; Never change AppId: Windows knows the installed app by it, and a new one installs a second copy beside the first.
AppId={{5655E6F2-048B-4A70-9A30-642B1BB60425}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
VersionInfoVersion={#AppVersion}
VersionInfoProductTextVersion={#AppVersion} (build {#BuildNumber}, {#Commit})
AppPublisher=WorkIt
AppPublisherURL=https://workitjobs.ai
AppSupportURL=https://workitjobs.ai/auto-apply/desktop
DefaultDirName={userpf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
LicenseFile={#LicenseFile}
SetupIconFile={#IconFile}
UninstallDisplayIcon={app}\{#Program}
UninstallDisplayName={#AppName}
OutputDir={#OutputFolder}
OutputBaseFilename={#OutputName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; A newer installer over a running app: it asks the app to close first, then starts it again.
CloseApplications=yes
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Each install replaces the whole folder: a file the new build no longer has must not stay behind.
Source: "{#AppFolder}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
Type: filesandordirs; Name: "{app}\*"

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#Program}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#Program}"; Tasks: desktopicon

[Registry]
; WorkIt's sign-in page sends the student back with a workit-auto-apply:// link: Windows starts the program with it,
; and the program hands it to the open window (apply.sign_in_link.deliver).
Root: HKCU; Subkey: "Software\Classes\{#Scheme}"; ValueType: string; ValueName: ""; ValueData: "URL:{#AppName}"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\{#Scheme}"; ValueType: string; ValueName: "URL Protocol"; ValueData: ""
Root: HKCU; Subkey: "Software\Classes\{#Scheme}\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: """{app}\{#Program}"",0"
Root: HKCU; Subkey: "Software\Classes\{#Scheme}\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#Program}"" ""%1"""

[UninstallDelete]
; The Workers' host files (chrome_host.WINDOWS_FOLDER): a .bat that starts this program, and its manifest. Only
; these leave the data folder; the student's own data stays.
Type: filesandordirs; Name: "{localappdata}\{#AppName}\native-hosts"

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    RegDeleteKeyIncludingSubkeys(HKCU, 'Software\Google\Chrome\NativeMessagingHosts\{#WorkerHost}');
end;

[Run]
Filename: "{app}\{#Program}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
