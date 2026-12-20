; Built by build.ps1, which passes AppVersion and StageDir.
; build.ps1 puts this file in the Python folder, to mark it as Sprechly's own.
#define RuntimeMarker "sprechly-runtime.txt"
#define AppGuid "6B0E4C1B-3B0B-4B52-9C0E-5A0D7C0F5E21"
[Setup]
; {{ is a literal {, so this is {GUID}, the ID earlier versions installed with.
AppId={{{#AppGuid}}
AppName=Sprechly
AppVersion={#AppVersion}
AppPublisher=Manav Thakkar
AppPublisherURL=https://github.com/manavthakkar/sprechly
DefaultDirName={localappdata}\Programs\Sprechly
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=sprechly.ico
UninstallDisplayIcon={app}\sprechly.ico
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
OutputDir=..\..\dist
OutputBaseFilename=Sprechly-Setup-{#AppVersion}

[Tasks]
Name: desktopicon; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[InstallDelete]
; An update must not leave old modules behind. Learner data lives in {localappdata}\Sprechly.
; Only a folder with Sprechly's marker: setup /DIR= can point anywhere.
; Deleted before the new files are copied: a setup that fails halfway leaves Sprechly
; broken until setup runs again (learner data is untouched). Installing beside it and
; swapping folders would avoid that, but fails while Sprechly runs and hides the files
; from uninstall, which is likelier than a failed setup.
Type: filesandordirs; Name: "{app}\python"; Check: OwnsRuntime

[Files]
Source: "{#StageDir}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Sprechly"; Filename: "{app}\python\python.exe"; Parameters: "-I ""{app}\launch.py"""; WorkingDir: "{app}"; IconFilename: "{app}\sprechly.ico"
Name: "{autodesktop}\Sprechly"; Filename: "{app}\python\python.exe"; Parameters: "-I ""{app}\launch.py"""; WorkingDir: "{app}"; IconFilename: "{app}\sprechly.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\python\python.exe"; Parameters: "-I ""{app}\launch.py"""; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,Sprechly}"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
; Files Python or uv wrote later too. Setup never installs into someone else's python folder.
Type: filesandordirs; Name: "{app}\python"

[Code]
// Sprechly installed here before, by a version without the marker.
function InstalledHereBefore: Boolean;
var
  Location: String;
begin
  Result := RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{' + '{#AppGuid}' + '}_is1',
    'Inno Setup: App Path', Location) and (CompareText(RemoveBackslash(Location), RemoveBackslash(ExpandConstant('{app}'))) = 0);
end;

function OwnsRuntime: Boolean;
begin
  // Versions before the marker count only if Sprechly's own modules are still in there,
  // since someone may have replaced the folder after installing.
  Result := FileExists(ExpandConstant('{app}\python\{#RuntimeMarker}')) or
    (InstalledHereBefore and FileExists(ExpandConstant('{app}\python\Lib\site-packages\server.py'))
     and DirExists(ExpandConstant('{app}\python\Lib\site-packages\sprechly')));
end;

// A file still in use (Sprechly just closing) stays behind; mark the rest as Sprechly's,
// so installing again does not refuse it.
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if (CurUninstallStep = usPostUninstall) and DirExists(ExpandConstant('{app}\python')) then
    SaveStringToFile(ExpandConstant('{app}\python\{#RuntimeMarker}'), 'Left by the Sprechly uninstaller.', False);
end;

function IsEmptyDir(Dir: String): Boolean;
var
  Found: TFindRec;
begin
  Result := True;
  if FindFirst(Dir + '\*', Found) then
    try
      repeat
        if (Found.Name <> '.') and (Found.Name <> '..') then
          Result := False;
      until not Result or not FindNext(Found);
    finally
      FindClose(Found);
    end;
end;

// Setup replaces {app}\python on every update, so it must never adopt someone else's.
function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if DirExists(ExpandConstant('{app}\python')) and not IsEmptyDir(ExpandConstant('{app}\python')) and not OwnsRuntime then
    Result := ExpandConstant('{app}') + ' already has a "python" folder that is not Sprechly''s. Install Sprechly in another folder.';
end;
