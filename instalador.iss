; Instalador de Pernocentro Emanuel (abrir con Inno Setup y pulsar F9)
[Setup]
AppName=Pernocentro Emanuel
AppVersion=1.0
; Se instala en la carpeta del usuario: el programa necesita escribir su base junto al .exe
DefaultDirName={localappdata}\Programs\Pernocentro
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
SetupIconFile=app\recursos\icono.ico
UninstallDisplayIcon={app}\Pernocentro.exe
OutputDir=instalador_salida
OutputBaseFilename=Instalar_Pernocentro
CloseApplications=yes

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "escritorio"; Description: "Crear un icono en el escritorio"

[Files]
; Solo el programa: la base de datos NO se incluye, se crea al abrirlo por primera vez
Source: "dist\Pernocentro.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Pernocentro Emanuel"; Filename: "{app}\Pernocentro.exe"
Name: "{autodesktop}\Pernocentro Emanuel"; Filename: "{app}\Pernocentro.exe"; Tasks: escritorio
