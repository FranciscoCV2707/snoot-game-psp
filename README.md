# Snoot Game para PSP y PSP Go

Port nativo e independiente del port de PlayStation 1. Hecho por fans; el juego original y sus recursos pertenecen a Cavemanon. El idioma incluido en este port es español.

PSP y PSP Go comparten el mismo `EBOOT.PBP`. En PSP se instala en `ms0:/PSP/GAME/SNOOT/`; en PSP Go también puede instalarse en `ef0:/PSP/GAME/SNOOT/`. El ejecutable detecta ambas rutas. Copia `build/psp/` a una carpeta `PSP/GAME/SNOOT/` en la Memory Stick o memoria interna, junto con `build/psp-data/DATA/`. El empaquetador crea un ZIP listo para copiar. También se puede abrir el EBOOT con PPSSPP.

## Requisitos para compilar

- Windows 10/11, Python 3.12, Docker Desktop y FFmpeg (`ffmpeg` y `ffprobe` disponibles en PATH).
- Dependencias Python de `requirements.txt`.
- Una copia legal del código y recursos de Snoot Game original. Por defecto, el build busca `E:\snoot\snootgame\game`; se puede usar otra ruta con `--game` y `SNOOT_SOURCE`.
- Docker descarga la imagen fijada de `pspdev/pspdev` durante el primer build.

Este repositorio no incluye los recursos originales del juego. El proceso genera sus datos PSP directamente desde el directorio original; no usa los datos del port de PS1.

## Build rápido (PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m tools.snoot_source --game 'E:\snoot\snootgame\game'
python platforms\psp\build.py
python tools\snoot_source\package.py
```

Los datos quedan en `build/psp-data/DATA/` y el ejecutable de desarrollo en `build/psp/EBOOT.PBP`. El ZIP empaquetado queda en `dist/SnootGame-PSP-fuente-preview.zip`; su carpeta interna `PSP/GAME/SNOOT/` se copia a la raíz de la Memory Stick o a la memoria interna de PSP Go. Consulta [`docs/platforms/psp.md`](docs/platforms/psp.md) para instrucciones y opciones adicionales.

## Alcance

- Código fuente del port original para PSP, basado en el motor C compartido y SDL2 para PSP.
- Menú nativo compuesto desde el arte y la traducción española del juego original.
- Audio Ogg/Vorbis y datos compilados desde la fuente original.
- PSP Go es una variante de instalación y almacenamiento del mismo build; no requiere un segundo ejecutable.
- El backend de Vita y los ports de PS1/PS2 no forman parte de este repositorio.

## Créditos y licencias

Lee [`CREDITS.md`](CREDITS.md) y [`docs/licencias.md`](docs/licencias.md). Este proyecto no es oficial ni está afiliado con Cavemanon o Sony. Respeta las licencias del juego original y publica las fuentes correspondientes junto con cualquier distribución del port.

