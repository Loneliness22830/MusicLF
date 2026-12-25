; Інсталятор нової програми Music L.F. (Inno Setup 6: https://jrsoftware.org/isinfo.php). Збирає його make_installer.bat.
; Усе потрібне всередині: програма, Python, бібліотеки, ffmpeg. Токен, черга й архів сюди НЕ потрапляють.
; Перевірка без вікон: MusicLF-Setup.exe /VERYSILENT /DIR="D:\MusicLF" /OLD="C:\MUSICLF"

#define AppName "Music L.F."
#define Exe "MusicLF-PC.exe"
#ifndef Src
  #define Src "."
#endif
; версія — з whatsnew.py, щоб інсталятор не ставив старішу поверх новішої
#define F FileOpen(AddBackslash(Src) + "whatsnew.py")
#define Ver ""
#sub ReadVer
  #define L FileRead(F)
  #if Pos('VERSION = "', L) == 1
    #define public Ver Copy(L, 12, Len(L) - 12)
  #endif
#endsub
#for {0; !FileEof(F) && Ver == ""; 0} ReadVer
#expr FileClose(F)

[Setup]
AppId={{B7E1C3A2-5D44-4C0E-9A53-6F1D2E8B7C90}
AppName={#AppName}
AppVersion={#Ver}
AppVerName={#AppName}
AppPublisher={#AppName}
DefaultDirName={sd}\MusicLF
DisableProgramGroupPage=yes
DisableDirPage=no
DirExistsWarning=no
DisableWelcomePage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir=installer
OutputBaseFilename=MusicLF-Setup
SetupIconFile={#Src}\native\icon.ico
WizardImageFile={#Src}\native\setup_big.bmp
WizardSmallImageFile={#Src}\native\setup_small.bmp
UninstallDisplayIcon={app}\{#Exe}
UninstallDisplayName={#AppName}
Compression=lzma2/ultra64
SolidCompression=yes
LZMAUseSeparateProcess=yes
WizardStyle=modern
CloseApplications=no
ShowLanguageDialog=no

[Languages]
Name: "uk"; MessagesFile: "compiler:Languages\Ukrainian.isl"

[Messages]
uk.WelcomeLabel1=Встановлення Music L.F.
uk.WelcomeLabel2=Програма поставиться в папку, яку ти обереш. Усе потрібне вже всередині: інтернет і Python не потрібні.%n%nЯкщо Music L.F. зараз відкрита, закрий її, також біля годинника.
uk.FinishedHeadingLabel=Готово
uk.FinishedLabel=Music L.F. встановлено і є в меню «Пуск».%n%nПід час першого відкриття програма один раз запитає потрібні дані.%n%nПрограма працює біля годинника, навіть коли вікно закрите. Вимкнути зовсім можна кнопкою живлення в її меню.
uk.SelectDirLabel3=Обери папку для програми. Тут само лежатимуть черга, пісні, відео й архів, тож краще диск, де багато місця.
uk.SelectDirBrowseLabel=Щоб обрати іншу папку, натисни «Огляд».
uk.WizardSelectDir=Куди поставити
uk.SelectDirDesc=Папка для програми й усіх її файлів.
uk.ClickNext=Натисни «Далі», щоб продовжити.
uk.WizardSelectTasks=Додатково
uk.SelectTasksDesc=Це можна змінити й потім.
uk.SelectTasksLabel2=Познач, що потрібно, і натисни «Далі».
uk.WizardReady=Усе готово
uk.ReadyLabel1=Перевір і натисни «Встановити».
uk.ReadyLabel2a=Щоб щось змінити, натисни «Назад».
uk.ReadyLabel2b=Натисни «Встановити», щоб почати.
uk.WizardInstalling=Встановлюю
uk.InstallingLabel=Зачекай, це хвилина-дві.
uk.ClickFinish=Натисни «Готово».
uk.ExitSetupTitle=Вийти?
uk.ExitSetupMessage=Програму ще не встановлено. Вийти?
uk.ConfirmUninstall=Видалити %1? Твої дані (черга, пісні, відео, архів, налаштування) залишаться.
uk.UninstalledAll=%1 видалено.

[Tasks]
Name: "desktop"; Description: "Ярлик на робочому столі"
Name: "autostart"; Description: "Запускати разом із Windows (щоб пости виходили й після перезавантаження)"

[InstallDelete]
Type: filesandordirs; Name: "{app}\pc_files"
Type: filesandordirs; Name: "{app}\__pycache__"
Type: filesandordirs; Name: "{app}\native\__pycache__"
Type: files; Name: "{app}\.files_ok"
Type: files; Name: "{app}\native_adopt.txt"
; раніше ярлик лежав в окремій папці меню «Пуск»
Type: filesandordirs; Name: "{userprograms}\Music L.F"

[Files]
Source: "{#Src}\{#Exe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Src}\pc_files\*"; DestDir: "{app}\pc_files"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Src}\native\*"; DestDir: "{app}\native"; Excludes: "__pycache__,*.pyc,build.spec,requirements.txt"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Src}\*.py"; DestDir: "{app}"; Excludes: "tg_config.py"; Flags: ignoreversion
Source: "{#Src}\README.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Src}\ffmpeg\ffmpeg.exe"; DestDir: "{app}\ffmpeg"; Flags: ignoreversion
Source: "{#Src}\ffmpeg\ffprobe.exe"; DestDir: "{app}\ffmpeg"; Flags: ignoreversion

[Dirs]
Name: "{app}\video"
Name: "{app}\music"

[Icons]
Name: "{userprograms}\{#AppName}"; Filename: "{app}\{#Exe}"; WorkingDir: "{app}"; AppUserModelID: "MusicLF.PC"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\{#Exe}"; WorkingDir: "{app}"; AppUserModelID: "MusicLF.PC"; Tasks: desktop

[Run]
Filename: "{app}\{#Exe}"; Description: "Відкрити {#AppName}"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\{#Exe}"; Parameters: "--quit"; WorkingDir: "{app}"; Flags: runhidden; RunOnceId: "quit"
Filename: "{app}\{#Exe}"; Parameters: "--autostart off"; WorkingDir: "{app}"; Flags: runhidden; RunOnceId: "autostart"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\pc_files"
Type: filesandordirs; Name: "{app}\native"
Type: filesandordirs; Name: "{app}\ffmpeg"
Type: filesandordirs; Name: "{app}\__pycache__"
Type: filesandordirs; Name: "{app}\updates"
Type: filesandordirs; Name: "{app}\.thumbs"
Type: files; Name: "{app}\native.log"
Type: files; Name: "{app}\native_adopt.txt"
Type: files; Name: "{app}\.files_ok"
Type: files; Name: "{app}\scheduler.lock"

[Code]
var
  OldPage: TWizardPage;
  UseOld, UseNew: TNewRadioButton;
  OldDir: TNewEdit;
  OldBrowse: TNewButton;
  WithDone: TNewCheckBox;
  OldNote: TNewStaticText;
  SizedFor: String;

function HasData(Dir: String): Boolean;
begin
  Result := (Dir <> '') and (FileExists(Dir + '\credentials.json') or FileExists(Dir + '\settings.json') or DirExists(Dir + '\queue'));
end;

{ Уже налаштована програма: ставимо поверх і нічого не переносимо. }
function Configured(Dir: String): Boolean;
begin
  Result := FileExists(Dir + '\credentials.json');
end;

{ Папка, у яку дані з цієї вже перенесено (moved.json), або порожньо. }
function MovedTo(Dir: String): String;
var
  A: AnsiString;
  S: String;
  I: Integer;
begin
  Result := '';
  if not LoadStringFromFile(Dir + '\moved.json', A) then Exit;
  S := UTF8Decode(A);
  I := Pos('"to": "', S);
  if I = 0 then Exit;
  S := Copy(S, I + 7, Length(S));
  I := Pos('"', S);
  if I = 0 then Exit;
  S := Copy(S, 1, I - 1);
  StringChangeEx(S, '\\', '\', True);
  if HasData(S) then Result := S;
end;

function Follow(Dir: String): String;
var
  I: Integer;
begin
  Result := RemoveBackslashUnlessRoot(Trim(Dir));
  for I := 1 to 5 do
    if MovedTo(Result) <> '' then Result := MovedTo(Result);
end;

function FindOld(): String;
var
  I: Integer;
  C: array of String;
  Prev: String;
begin
  Result := ExpandConstant('{param:OLD|}');
  if Result <> '' then Exit;
  { куди ставили минулого разу }
  Prev := '';
  RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{B7E1C3A2-5D44-4C0E-9A53-6F1D2E8B7C90}_is1', 'InstallLocation', Prev);
  C := [RemoveBackslashUnlessRoot(Prev), ExpandConstant('{sd}\MUSICLF'), 'D:\MUSICLF', 'E:\MUSICLF', ExpandConstant('{userdesktop}\MUSICLF'), ExpandConstant('{userdocs}\MUSICLF'), ExpandConstant('{localappdata}\MusicLF')];
  for I := 0 to GetArrayLength(C) - 1 do
    if (C[I] <> '') and HasData(C[I]) then begin
      Result := Follow(C[I]);
      Exit;
    end;
end;

function DirBytes(Dir: String): Int64;
var
  R: TFindRec;
begin
  Result := 0;
  if FindFirst(Dir + '\*', R) then
  try
    repeat
      if (R.Attributes and FILE_ATTRIBUTE_DIRECTORY) <> 0 then begin
        if (R.Name <> '.') and (R.Name <> '..') then
          Result := Result + DirBytes(Dir + '\' + R.Name);
      end else
        Result := Result + Int64(R.SizeHigh) * 65536 * 65536 + R.SizeLow;
    until not FindNext(R);
  finally
    FindClose(R);
  end;
end;

procedure ShowSize();
var
  Mb: Int64;
begin
  if SizedFor = OldDir.Text then Exit;
  SizedFor := OldDir.Text;
  if DirExists(OldDir.Text + '\done') then begin
    Mb := DirBytes(OldDir.Text + '\done') div 1048576;
    WithDone.Caption := 'Разом з архівом опублікованих постів (' + IntToStr(Mb) + ' МБ)';
  end else
    WithDone.Caption := 'Разом з архівом опублікованих постів';
end;

procedure OldChanged(Sender: TObject);
begin
  OldDir.Enabled := UseOld.Checked;
  OldBrowse.Enabled := UseOld.Checked;
  WithDone.Enabled := UseOld.Checked;
end;

procedure OldBrowseClick(Sender: TObject);
var
  D: String;
begin
  D := OldDir.Text;
  if BrowseForFolder('Обери стару папку Music L.F.', D, False) then begin
    OldDir.Text := D;
    ShowSize();
  end;
end;

procedure InitializeWizard();
var
  Y: Integer;
begin
  OldPage := CreateCustomPage(wpSelectDir, 'Твої дані', 'Програму вже використовували на цьому комп’ютері?');
  UseOld := TNewRadioButton.Create(OldPage);
  UseOld.Parent := OldPage.Surface;
  UseOld.Width := OldPage.SurfaceWidth;
  UseOld.Height := ScaleY(20);
  UseOld.Caption := 'Так, перенести дані зі старої папки:';
  UseOld.OnClick := @OldChanged;
  Y := ScaleY(26);
  OldBrowse := TNewButton.Create(OldPage);
  OldBrowse.Parent := OldPage.Surface;
  OldBrowse.Caption := 'Огляд…';
  OldBrowse.Width := ScaleX(84);
  OldBrowse.Height := ScaleY(25);
  OldBrowse.Left := OldPage.SurfaceWidth - OldBrowse.Width;
  OldBrowse.Top := Y - ScaleY(1);
  OldBrowse.OnClick := @OldBrowseClick;
  OldDir := TNewEdit.Create(OldPage);
  OldDir.Parent := OldPage.Surface;
  OldDir.Left := ScaleX(18);
  OldDir.Top := Y;
  OldDir.Width := OldBrowse.Left - OldDir.Left - ScaleX(8);
  Y := Y + ScaleY(32);
  WithDone := TNewCheckBox.Create(OldPage);
  WithDone.Parent := OldPage.Surface;
  WithDone.Left := ScaleX(18);
  WithDone.Top := Y;
  WithDone.Width := OldPage.SurfaceWidth - ScaleX(18);
  WithDone.Height := ScaleY(20);
  WithDone.Checked := ExpandConstant('{param:NOARCHIVE|0}') = '0';
  Y := Y + ScaleY(28);
  OldNote := TNewStaticText.Create(OldPage);
  OldNote.Parent := OldPage.Surface;
  OldNote.AutoSize := False;
  OldNote.WordWrap := True;
  OldNote.Left := ScaleX(18);
  OldNote.Top := Y;
  OldNote.Width := OldPage.SurfaceWidth - ScaleX(18);
  OldNote.Height := ScaleY(66);
  OldNote.Caption := 'Скопіюються токен, налаштування, черга, пісні, відео й реклама. Стара папка залишиться, але публікація в ній вимкнеться, щоб пости не вийшли двічі. Без архіву «Історія» буде порожня.';
  Y := Y + ScaleY(78);
  UseNew := TNewRadioButton.Create(OldPage);
  UseNew.Parent := OldPage.Surface;
  UseNew.Top := Y;
  UseNew.Width := OldPage.SurfaceWidth;
  UseNew.Height := ScaleY(20);
  UseNew.Caption := 'Ні, почати з чистої програми';
  UseNew.OnClick := @OldChanged;
  OldDir.Text := FindOld();
  UseOld.Checked := OldDir.Text <> '';
  UseNew.Checked := OldDir.Text = '';
  OldChanged(nil);
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  { у папці вже є дані: це оновлення на місці, переносити нічого }
  Result := (PageID = OldPage.ID) and Configured(WizardDirValue);
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = OldPage.ID then ShowSize();
  { токен і канал уже є: перенесені або програму поставлено поверх }
  if (CurPageID = wpFinished) and Configured(ExpandConstant('{app}')) then
    WizardForm.FinishedLabel.Caption := 'Music L.F. встановлено і є в меню «Пуск». Твої дані на місці, вводити нічого не треба.' + #13#10#13#10 + 'Програма працює біля годинника, навіть коли вікно закрите. Вимкнути зовсім можна кнопкою живлення в її меню.' + #13#10#13#10 + 'Натисни «Готово».';
end;

function CanWrite(Dir: String): Boolean;
var
  Up, T: String;
begin
  Up := RemoveBackslashUnlessRoot(Dir);
  if DirExists(Up) then begin
    T := AddBackslash(Up) + '~musiclf.tmp';
    Result := SaveStringToFile(T, 'x', False);
    if Result then DeleteFile(T);
    Exit;
  end;
  while not DirExists(Up) do begin
    if ExtractFileDir(Up) = Up then begin
      Result := False;
      Exit;
    end;
    Up := ExtractFileDir(Up);
  end;
  T := AddBackslash(Up) + '~musiclf.tmp';
  Result := CreateDir(T);
  if Result then RemoveDir(T);
end;

function IsEmpty(Dir: String): Boolean;
var
  R: TFindRec;
begin
  Result := True;
  if FindFirst(Dir + '\*', R) then
  try
    repeat
      if (R.Name <> '.') and (R.Name <> '..') then Result := False;
    until not Result or not FindNext(R);
  finally
    FindClose(R);
  end;
end;

function Inside(Dir, Root: String): Boolean;
begin
  Result := (Root <> '') and (Pos(Lowercase(AddBackslash(Root)), Lowercase(AddBackslash(Dir))) = 1);
end;

function InstalledVer(Dir: String): String;
var
  S: TArrayOfString;
  I: Integer;
begin
  Result := '';
  if LoadStringsFromFile(Dir + '\whatsnew.py', S) then
    for I := 0 to GetArrayLength(S) - 1 do
      if Pos('VERSION = "', S[I]) = 1 then begin
        Result := Copy(S[I], 12, Length(S[I]) - 12);
        Exit;
      end;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  D: String;
begin
  Result := True;
  if CurPageID = wpSelectDir then begin
    D := WizardDirValue;
    if Inside(D, ExpandConstant('{commonpf32}')) or Inside(D, ExpandConstant('{commonpf64}')) or Inside(D, ExpandConstant('{win}')) then begin
      SuppressibleMsgBox('У Program Files і Windows програмі не можна вільно зберігати файли, а поруч із нею лежать черга й налаштування.' + #13#10#13#10 + 'Обери іншу папку, наприклад ' + ExpandConstant('{sd}') + '\MusicLF.', mbError, MB_OK, IDOK);
      Result := False;
    end else if not CanWrite(D) then begin
      SuppressibleMsgBox('Windows не дає записувати в цю папку. Обери іншу, наприклад ' + ExpandConstant('{sd}') + '\MusicLF.', mbError, MB_OK, IDOK);
      Result := False;
    end else if CompareStr(InstalledVer(D), '{#Ver}') > 0 then
      Result := SuppressibleMsgBox('У цій папці вже новіша версія програми (' + InstalledVer(D) + '), а тут {#Ver}. Поставити старішу?', mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDYES) = IDYES
    else if Configured(D) then
      Result := SuppressibleMsgBox('У цій папці вже є Music L.F. Оновити її?' + #13#10#13#10 + 'Черга, налаштування, пісні й архів лишаться на місці.', mbConfirmation, MB_YESNO, IDYES) = IDYES
    else if not IsEmpty(D) then
      Result := SuppressibleMsgBox('Папка ' + D + ' не порожня. Поставити програму туди?', mbConfirmation, MB_YESNO, IDYES) = IDYES;
  end else if (CurPageID = OldPage.ID) and UseOld.Checked then begin
    OldDir.Text := Follow(OldDir.Text);
    if not HasData(OldDir.Text) then begin
      SuppressibleMsgBox('У цій папці немає даних Music L.F. Обери ту, де лежать credentials.json, settings.json і папка queue.', mbError, MB_OK, IDOK);
      Result := False;
    end;
  end;
end;

function Migrating(): Boolean;
begin
  Result := UseOld.Checked and (OldDir.Text <> '') and not Configured(WizardDirValue) and (CompareText(RemoveBackslashUnlessRoot(OldDir.Text), RemoveBackslashUnlessRoot(WizardDirValue)) <> 0);
end;

function UpdateReadyMemo(Space, NewLine, MemoUserInfoInfo, MemoDirInfo, MemoTypeInfo, MemoComponentsInfo, MemoGroupInfo, MemoTasksInfo: String): String;
begin
  Result := MemoDirInfo + NewLine;
  if Configured(WizardDirValue) then
    Result := Result + NewLine + 'Твої дані:' + NewLine + Space + 'лишаться на місці, оновиться лише програма' + NewLine
  else if Migrating() then begin
    Result := Result + NewLine + 'Твої дані:' + NewLine + Space + 'скопіюються з ' + OldDir.Text;
    if not WithDone.Checked then Result := Result + ' (без архіву)';
    Result := Result + NewLine;
  end;
  if MemoTasksInfo <> '' then Result := Result + NewLine + MemoTasksInfo;
end;

function Locked(FileName: String): Boolean;
var
  S: TFileStream;
begin
  Result := False;
  if not FileExists(FileName) then Exit;
  try
    S := TFileStream.Create(FileName, fmOpenReadWrite or fmShareExclusive);
    S.Free;
  except
    Result := True;
  end;
end;

{ Програма ще відкрита: просимо закритись саму, а якщо не чує (стара версія) — закриваємо. }
function CloseApp(Dir: String): Boolean;
var
  Code, I: Integer;
begin
  Result := True;
  if not Locked(Dir + '\{#Exe}') then Exit;
  if FileExists(Dir + '\native\service.py') then begin
    Exec(Dir + '\{#Exe}', '--quit', Dir, SW_HIDE, ewNoWait, Code);
    for I := 1 to 40 do begin
      Sleep(250);
      if not Locked(Dir + '\{#Exe}') then Exit;
    end;
  end;
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/IM {#Exe} /F', '', SW_HIDE, ewWaitUntilTerminated, Code);
  for I := 1 to 20 do begin
    Sleep(250);
    if not Locked(Dir + '\{#Exe}') then Exit;
  end;
  Result := False;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if not CloseApp(WizardDirValue) then
    Result := 'Music L.F. ще працює. Закрий її, також біля годинника, і спробуй ще раз.';
  if (Result = '') and Migrating() then
    CloseApp(OldDir.Text);
end;

function AdoptText(): String;
var
  S: AnsiString;
begin
  Result := '';
  if LoadStringFromFile(ExpandConstant('{app}\native_adopt.txt'), S) then Result := UTF8Decode(S);
  if Result = '' then Result := 'Не вдалося перенести дані.';
end;

procedure Adopt();
var
  Code: Integer;
  P: String;
begin
  P := '--adopt "' + OldDir.Text + '"';
  if not WithDone.Checked then P := P + ' --no-archive';
  if WizardSilent then P := P + ' --quiet';
  WizardForm.StatusLabel.Caption := 'Переношу твої дані…';
  WizardForm.FilenameLabel.Caption := OldDir.Text;
  while True do begin
    if not Exec(ExpandConstant('{app}\{#Exe}'), P, ExpandConstant('{app}'), SW_SHOW, ewWaitUntilTerminated, Code) then Code := 1;
    Log('adopt: ' + IntToStr(Code) + ' ' + AdoptText());
    if Code = 0 then Exit;
    if SuppressibleMsgBox(AdoptText() + #13#10#13#10 + 'Повторити? Якщо ні, програма встановиться без старих даних. Перенести їх можна пізніше: запусти інсталятор ще раз.', mbError, MB_RETRYCANCEL, IDCANCEL) <> IDRETRY then Exit;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Code: Integer;
begin
  if (CurStep = ssInstall) then
    { запам’ятовуємо до копіювання: після нього папка вже не порожня }
    WizardForm.Tag := Ord(Migrating());
  if CurStep = ssPostInstall then begin
    if WizardForm.Tag = 1 then Adopt();
    if WizardIsTaskSelected('autostart') then
      Exec(ExpandConstant('{app}\{#Exe}'), '--autostart on', ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, Code);
    DeleteFile(ExpandConstant('{app}\native_adopt.txt'));
  end;
end;

{ --- видалення: прибираємо програму, дані людини лишаємо --- }
procedure CurUninstallStepChanged(Step: TUninstallStep);
var
  R: TFindRec;
  D: String;
begin
  D := ExpandConstant('{app}');
  if Step = usUninstall then CloseApp(D);
  if Step = usPostUninstall then begin
    if FindFirst(D + '\*.py', R) then
    try
      repeat
        if CompareText(R.Name, 'tg_config.py') <> 0 then DeleteFile(D + '\' + R.Name);
      until not FindNext(R);
    finally
      FindClose(R);
    end;
    RemoveDir(D + '\video');
    RemoveDir(D + '\music');
    if FileExists(ExpandConstant('{userappdata}\MusicLF\account.json')) then
      if SuppressibleMsgBox('Забути й дані для входу (токен бота, канал, вхід у Telegram)?' + #13#10#13#10 + 'Якщо ні, то після нового встановлення вводити їх не доведеться.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES then
        DelTree(ExpandConstant('{userappdata}\MusicLF'), True, True, True);
    if HasData(D) then
      SuppressibleMsgBox('Програму видалено. Твої дані (черга, пісні, відео, архів, налаштування) лишились у папці ' + D + '. Якщо вони не потрібні, видали папку самостійно.', mbInformation, MB_OK, IDOK);
  end;
end;
