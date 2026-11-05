<div align="center">

# Snoot Game para PSP

**Port no oficial en español para PlayStation Portable y PSP Go**

Hecho por **Pako Tako** · Adaptado directamente desde el código fuente original de Snoot Game

![Plataforma](https://img.shields.io/badge/plataforma-PSP%20%7C%20PSP%20Go-3151a3)
![Idioma](https://img.shields.io/badge/idioma-espa%C3%B1ol-2ea44f)
![Motor](https://img.shields.io/badge/motor-C%20%2B%20SDL2-6f42c1)
![Estado](https://img.shields.io/badge/estado-port%20en%20desarrollo-orange)

[Capturas](#capturas) · [Instalación](#instalación) · [Compilar](#compilar-desde-el-código) · [Controles](#controles) · [Selector de desarrollo](#selector-de-capítulos-para-desarrolladores)

[⬇️ Descargar la build de PSP y PSP Go](https://github.com/FranciscoCV2707/snoot-game-psp/releases/latest)

</div>

---

## El proyecto

Una adaptación nativa de **Snoot Game** para PSP. El juego se compila desde el código fuente original de Ren'Py y genera sus propios recursos para PSP; no depende del port de PS1 ni reutiliza sus gráficos reducidos.

PSP y PSP Go comparten el mismo ejecutable. En PSP Go también se admite instalar el juego en la memoria interna.

> Este port es un proyecto de fans en desarrollo. Las capturas son del build ejecutado en PPSSPP; todavía falta validar el funcionamiento en consolas PSP y PSP Go físicas.

## Capturas

<p align="center">
  <img src="docs/img/psp-menu.png" width="480" alt="Menú principal del port PSP en PPSSPP">
  <br><sub>Menú principal en PPSSPP.</sub>
</p>

<p align="center">
  <img src="docs/img/psp-escena-1.png" width="480" alt="Escena de Snoot Game en el port PSP">
  <img src="docs/img/psp-escena-2.png" width="480" alt="Segunda escena de Snoot Game en el port PSP">
  <br><sub>Escenas capturadas en PPSSPP a resolución de PSP.</sub>
</p>

## Qué incluye

- Interfaz adaptada a la pantalla y los controles de PSP, con el menú del juego como referencia.
- Juego y textos en español; las imágenes opcionales están activadas.
- Audio Ogg/Vorbis y recursos convertidos desde la instalación original.
- Guardado, galería, capítulos extra y opciones del port.
- Un mismo `EBOOT.PBP` para PSP y PSP Go.

## Instalación

1. Descarga y descomprime el paquete de la sección **Releases**. Si todavía no hay una publicación, compílalo siguiendo los pasos de abajo.
2. Copia la carpeta `PSP/GAME/SNOOT` a `PSP/GAME/` en la Memory Stick.
3. En PSP Go, también puedes copiarla a `ef0:/PSP/GAME/` para usar la memoria interna.
4. Abre **Snoot Game** desde el menú **Juego**.

En PPSSPP, coloca `SNOOT` en `PSP/GAME/` dentro de la Memory Stick configurada. El paquete contiene `EBOOT.PBP` y `DATA/`; conserva ambos.

## Controles

| PSP | Acción |
|:---:|---|
| ✕ | Aceptar y avanzar el texto |
| ◯ | Volver |
| Cruceta / stick | Navegar y elegir |
| START | Abrir la pausa |
| R | Saltar texto ya leído |
| L / R | Cambiar de categoría o imagen en la galería |
| □ | Ampliar una imagen de la galería |

## Selector de capítulos para desarrolladores

El port incluye un menú de prueba oculto para iniciar directamente la historia o capítulos individuales. Para abrirlo:

1. Ve a la pantalla del título.
2. Mantén presionados **L + R**.
3. Sin soltar L y R, pulsa **SELECT**.
4. Usa la cruceta para elegir y **✕** para iniciar. Pulsa **◯** para volver al título.

El menú se llama **“Menú de capítulos (desarrollo)”**. Es una herramienta de desarrollo y no aparece entre las opciones normales del menú principal.

## Compilar desde el código

### Requisitos

- Windows 10/11 y Python 3.12.
- Docker Desktop para el toolchain `pspdev/pspdev`.
- FFmpeg, con `ffmpeg` y `ffprobe` en `PATH`.
- Una copia legal del juego original. El repositorio busca `E:\snoot\snootgame\game` por defecto; se puede indicar otra ubicación.

El repositorio no contiene los guiones, imágenes, música ni demás archivos originales. Debes tenerlos localmente para generar los datos.

### Pasos (PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# Generar recursos PSP directamente desde el juego original
python -m tools.snoot_source --game 'E:\snoot\snootgame\game'

# Compilar el EBOOT y crear el paquete instalable
python platforms\psp\build.py
python tools\snoot_source\package.py
```

El ejecutable queda en `build/psp/EBOOT.PBP`. El paquete instalable se genera como `dist/SnootGame-PSP-fuente-preview.zip`. La guía de [compilación para PSP](docs/platforms/psp.md) documenta el build y las pruebas; las notas del [menú nativo](docs/psp-native-menu.md) describen su adaptación.

## Créditos y licencias

**Port para PSP y PSP Go:** Pako Tako.

**Juego original, historia, arte, música y traducción:** Cavemanon y colaboradores. Snoot Game pertenece a sus autores originales. Este port no es oficial ni está afiliado con Cavemanon o Sony.

Consulta [`CREDITS.md`](CREDITS.md) y [`docs/licencias.md`](docs/licencias.md) para los créditos y requisitos de distribución.

---

<div align="center"><sub>Proyecto de fans · El juego original pertenece a sus respectivos autores.</sub></div>
