# PSP (T-501)

## Galeria verificada con renderer acelerado (2026-11-03)

`python -m tools.profile.check_psp_gallery --accelerated` recorre la cuadricula, visor, zoom, paneo y animacion con
PPSSPP/D3D11. La API WebSocket `gpu.buffer.renderColor` y `gpu.buffer.screenshot` devuelve `Could not download output`
para este homebrew; el arnes pausa la emulacion en cada marcador y captura el area de presentacion de la ventana visible
de PPSSPP. Las nueve capturas coinciden con el render de PC: error RGB medio entre 0.68 y 2.51/255. El reporte y las
imagenes estan en `build/psp-gallery-unlocked-accelerated/`; `accelerated-contact.png` permite revisarlas juntas.

Esto verifica el renderer acelerado de PPSSPP, incluida la escena con desplazamiento. No sustituye una captura del GE de
una PSP fisica. El EBOOT release conserva el snapshot de transiciones por reemision de draws; esta prueba valida la
presentacion SDL, no lee VRAM ni certifica el hardware PSP/Go.

## Cadencia de presentacion (2026-11-02)

El renderer PSP ya no solicita `SDL_RENDERER_PRESENTVSYNC`: en PPSSPP el retorno de `SDL_RenderPresent` se detenia en rutas largas. El juego hace el swap y espera el VBlank con `sceDisplayWaitVblankStart()`. Los diez capitulos y las rutas `ruta-1`-`ruta-4` pasan frente a referencia en corridas dirigidas (14/14); `ruta-4` registra `END`, 12 613 eventos y `traces match`. El build VN_TRACE mostro 22 avisos de acceso a memoria, pero el EBOOT release completo la ruta sin esos avisos ni `DRAW_MISS`.

La prueba interactiva del EBOOT release en PPSSPP midio correlacion de audio `0.99999999997614` contra el OGG original y cero muestras cerca del clipping; el build instrumentado midio `58.388 FPS`. PSP/PSP Go fisicas, botones reales, memoria de hardware y `ef0:` siguen pendientes; PPSSPP no certifica esos puntos.

## Reposo de la consola (`scePowerTick` no basta: hace falta `sceKernelPowerLock`)

`ruta-4` con el perfil de PSP se paraba en el cuadro 12238 tras 26 min de PPSSPP. El log lo decía:
`SELF-POWERDOWN!` → `switchScreen('Main')` → `NativeShutdownGraphics`. Es el **reloj de reposo de la consola**: sin
botón, la PSP se suspende, y en los créditos el autotest pasa minutos sin pulsar nada. Con datos de PS1 la ruta
terminaba justo antes del disparador; con el perfil no.

**Lo que afirmé y resultó no ser:** añadí `scePowerTick(PSP_POWER_TICK_ALL)` por cuadro (`4a78103`) y di el problema por
cerrado porque `ruta-4` quedó PASS. Estaba mal: ese PASS pasó **porque cabía en el reloj**, no por el arreglo. Al
cambiar la fuente a FNT2 (más píxel que blitear, ~más lento) `ruta-4` **volvió a morir de `SELF-POWERDOWN`, ahora en el
cuadro 12118** (`build/batt_psp_font.log`, 13/14). O sea rearma el reloj de reposo pero no impide el SUSPEND.

**Tercera lectura, con los dos experimentos hechos.** Puesto el bloqueo, `ruta-4` **sigue parado en el cuadro 12118 y el
mismo evento** (`T|10143|12118|SHOW|tag=21;img=89`), pero ahora **sin `SELF-POWERDOWN`** y con la corrida viva 2 horas
(la batería anterior se cortó a los ~52 min). Como dos corridas de duración tan distinta mueren en el **mismo cuadro**,
no es cadencia ni reloj: **el juego se detiene ahí**. El apagado era la *consecuencia* de que PPSSPP se queda sin que
hacer. El bloqueo de energía sigue siendo correcto (quita el ruido del apagado y en hardware vale), pero **no es el
arreglo de `ruta-4`**, y decirlo sería mi tercer intento de cerrar esto con una correlación.

Datos del punto de parada: `I0089.IMG` en el perfil es un **sprite recortado** (`kind=1 logic=353x375
bmp=140x292@83,35`, RGBA4444, 81 760 bytes crudos); en PS1 el mismo id era `kind=1 logic=235x250 bmp=94x195@55,23`
con paleta. Los créditos usan `font_line_height() + 4` como paso de scroll, que con FNT2 pasó de 18 a 26 px: la escena
dura ~1,4x más cuadros, pero eso **no** produce un parada seca. Con la fuente de PS1, la batería paró en el 12238
(`img=80`, misma zona) y una corrida suelta de la misma disco dio PASS con `END` en el 15111: es decir, **la parada en
esa escena no es reproducible al 100 %** con la fuente vieja, y con FNT2 se repitió igual dos veces.

Nota: con los datos de PS1 las 14 rutas daban PASS en PPSSPP **antes** de este asunto y con la fuente de PS1; con el
perfil (imágenes verdaderas + FNT2) la batería dio 13/14 por este fallo, no por la paginación.

## Perfil propio en la consola (D29, 2026-10-30)

El build de PSP recibe el perfil y con eso la vista **y** el rectángulo de presentación dejan de ser los de PS1:

```
.venv\Scripts\python.exe platforms\psp\build.py --trace --profile psp     # EBOOT a 480x272, presentacion completa
VN_PROFILE=psp .venv\Scripts\python.exe -m tools.ctl run --target psp --scenario tests/scenarios/snoot-route-chapter_x2.yaml
VN_PROFILE=psp .venv\Scripts\python.exe tools\profile\sweep_profile.py psp psp    # las 14 rutas en PPSSPP
```

- `view_flags` + `presentation_flags` salen de una sola tabla (`tools/assetpipe/profiles.py`); antes `sdl_target.h`
  presentaba 360×272 centrado (`VIEW_X 60`), que con un render de 480 ancho lo aplasta a 0,75×.
- **make no mira CFLAGS para decidir qué recompilar**: `flags_changed()` deja un stamp `build/psp/.flags` y, si cambian
  las flags, se tira `obj/`. Sin eso, cambiar de perfil puede dejar el EBOOT con la vista anterior y dar por bueno un
  build que no cambió.
- Medido en PPSSPP con el perfil: `cd: raiz ms0:/PSP/GAME/SNOOT/DATA`, `video: renderer=PSP maxtex=512x512
  output=480x272 vista=0,0x480x272 escala=1` y la traza de `chapter_x1` **idéntica cuadro a cuadro** a la de PC con el
  mismo perfil (241 eventos). Como la paginación depende de la vista, eso es la prueba de que el perfil llegó al binario.
- **Las baterías de PSP con su perfil, en orden y con su causa** (para no volver a dar un número sin su contexto):
  1. **11/14** — `ruta-1/3/4` rotos porque **maté PPSSPP a mitad** para lanzar Vita3K encima. Medida inválida, mía.
  2. **13/14** (`build/batt_psp3.log`) — con las guardas `#ifndef` de presentación puestas; fallaba `ruta-4` por el
     reposo de la consola (cuadro 12238).
  3. **14/14 en PC** y `ruta-4` remedido suelto en PPSSPP **PASS** (`build/verdict.py psp ruta-4`, 12613 eventos) — esa
     es la línea que me hizo dar el reposo por arreglado con `scePowerTick`. No lo estaba.
  4. **13/14** (`build/batt_psp_font.log`) — con la fuente FNT2 del perfil, `ruta-4` **volvió** a morir de
     `SELF-POWERDOWN` (cuadro 12118, después del cual el log ya solo muestra el apagado). Prueba de que el tick no
     basta y de que el PASS anterior cabía en el reloj por poco.
  5. **`ruta-4` PASS suelto con `sceKernelPowerLock` quitado del diagnostico y cache 4** (T-644) -- PASS empirico; la atribucion anterior a VRAM fue incorrecta porque las texturas comunes de SDL PSP se almacenan en RAM. La diferencia entre cache 8 y cache 4 no aislo la causa del fallo.
  6. **10/10 capítulos PASS** (`build/batt_psp_final.log`, 2026-10-31) sobre el disco **reconvertido con el tramado de
     16 bits** (`90cf8b9`), con FNT2 y caché 4. Las 4 rutas: **13/13 PASS** — corté a mano antes de `ruta-4` porque el
     disco se iba a reconvertir con el alfa y las rutas iban a volver a medirse. Caveat honesto de esa corrida: los
     primeros ~6 min coincidieron con la batería de Vita3K todavía viva (por leer un log a medio escribir); afectó a
     `chapter_x1`/`x2`, que quedaron PASS, y la contención de CPU puede truncar una corrida (FAIL) pero no inventar un
     `traces match`.
  7. **14/14 PASS** (`build/batt_psp_final2.log`, 2026-10-31) — **la medida que queda como estado del port**: disco con
     el alfa tramado, cámara por vista (T-645) y snapshot por re-emisión (T-633), con el árbol cerrado en `a5db6a2`. En
     el log del emulador se ve el orden exacto: `no se pudo leer la pantalla (That operation is not supported)` →
     `snapshot por re-emision de N dibujos (recortados 0)`, o sea las 14 rutas pasaron **con las transiciones ya
     re-emitiendo**, no con el camino roto. Existe una octava corrida archivada como `build/batt_psp_alfa_mixed.log`
     que también dice 14/14 y **no vale**: le toqué fuentes por el medio y el barredor reconstruye antes de cada ruta.
- **Las transiciones: por qué no se veían y qué se hizo (2026-10-31).** El disolvimiento y el fundido se pintan desde
  una **copia del cuadro anterior** (`video_snapshot`), y esa copia se llenaba con `SDL_RenderReadPixels`, que en el
  driver PSP **no está soportado** — el fallo se tragaba sin imprimir nada, así que la copia llegaba vacía: un
  `TR_DISSOLVE` no cruzaba nada (corte seco) y un `TR_FADE` empezaba ya en negro. Son **4465 transiciones con copia en
  todo el juego** (`build/trans_counts.py psp`), 220 de las 235 del capítulo 1.
  Se implementó la lectura por `sceDisplayGetFrameBuf` (con el `bufferwidth=512` tratado como **pitch en píxeles**, que
  es lo que dice el SDK). La prueba reciente `check_psp_gallery.py` capturó el framebuffer de PPSSPP con
  `SoftwareRenderer=True`: nueve pantallas distintas coinciden con el render de PC a un m?ximo de 2.93/255. La prueba
  acelerada posterior tambi?n coincide con PC (m?ximo 2.51/255) mediante captura de la ventana visible de PPSSPP; el
  framebuffer de PSP f?sica sigue pendiente. El snapshot de transiciones del release contin?a usando reemisi?n de draws,
  no esta sonda experimental.
  **El arreglo que sí funciona y sí está medido** (`a5db6a2`) es no leer la pantalla: el motor arma cada cuadro como una
  lista de draws, así que `video_snapshot()` guarda esa lista del último cuadro completo y `video_snapshot_draw()` la
  **re-emite** modulada por el brillo del cruce. Medido en el banco de PC forzando el camino con
  `VN_SNAPSHOT_REPLAY=1`: 6 de 7 fotogramas de disolución **byte a byte idénticos** al camino de píxeles, y **14/14
  PASS en PC con la re-emisión forzada** (`build/pc_replay_14.log`). Diferencia conocida y sin explicar: en un
  fotograma (`e57_c`) falta la banda de la caja de diálogo (25,3 % de los píxeles); el control de dos corridas de
  píxeles entre sí (`build/px_vs_px.py`) descarta que sea timing.
- **El color del perfil, medido (2026-10-31).** RGB565/RGBA4444 **sin tramado** deja los degradados en bandas duras: en
  el cielo de la panorámica de la escuela (`I0004`) la columna da **30 niveles en 133 tramos** con saltos de 8, contra
  **28 en 319** de la paleta de PS1 con los mismos 5 bits y tramado. Por eso `convert.py` ahora aplica la matriz de 4×4
  de la PS1 (`noisy()`) antes de empaquetar en 16 bits cuando el perfil tiene `dither_strength` (PSP: 2). Después:
  **31 niveles en 557 tramos y la banda más ancha 3 px** (PS1 21 px, Vita 64 px — y las de Vita son colores planos del
  dibujo, no defecto, porque 8888 no cuantiza). Coste: +23 % en el LZ4 de esa imagen; los bytes de PS1 y Vita no cambian
  y la red de seguridad lo confirma (`897 archivos idénticos`). En el barrido de los 289 fondos del disco de PSP la
  mediana de banda ancha quedó en 3 px.
- Memoria de imagen PSP: el perfil actual usa 16 ranuras y `SDL_TARGET_RES_BYTES=3932160` (3.75 MiB) para texturas y bitmaps en RAM; no representa VRAM. `tests/test_sdl_psp_res_cache.py` compila el `res.c` real con esos límites y verifica presión de bytes, desalojo de precargas, protección de imágenes visibles y el límite de ranuras. La matriz release pasa las cuatro rutas en PSPModel 0 y 1; la medición de RAM/VRAM física sigue pendiente.
- **Escala de cámara corregida (T-645).** `SRC_PX(px) = px * VIEW_W / 1920` convierte coordenadas de la cámara y amplitudes de `vpunch`/`hpunch` para cada perfil. En PSP el encuadre C07 (`tx=2510`) pasa a 627 px; el PS1 conserva su escala y las capturas medidas en PPSSPP coinciden con el PC dentro del umbral documentado. Las tomas con zoom estático se precomponen desde los originales y reinician la cámara en runtime; `tests/test_snoot_camera_baked.py` verifica ese caso. La comprobación del framebuffer de hardware todavía está pendiente.
- Las trazas del perfil quedan en `build/ctl/psp/traces-psp/` (las de `traces/` son las del perfil PS1 del sprint 2026-10-29).

## Estado del sprint (PLAN.md D26, 2026-10-29)

Medidas en PPSSPP con `compare.mode: renpy`: las 14 rutas (los diez `chapter_x` y `ruta-1` a `ruta-4`) en PASS con el
backend SDL corregido. El arreglo que desbloqueó las rutas largas no es uno sino tres, contados en "Ritmo"; el port de
la PSP Go, en "PSP Go".

Dos cosas siguen abiertas y no son del motor:

- **Capturas**: `SDL_RenderReadPixels` responde `That operation is not supported` en el driver PSP de SDL2. La
  prueba de galer?a captura con `sceDisplayGetFrameBuf` y PPSSPP SoftwareRenderer; la corrida acelerada captura la
  ventana visible de PPSSPP porque su API GPU no puede leer el render target de este homebrew. Ambas pasan contra PC;
  el framebuffer de PSP f?sica sigue pendiente.
- **Memoria (D25, diagnostico actualizado 2026-11-02)**: las corridas historicas con cache de 24 vs. 8 imagenes no aislaron una causa de VRAM. El renderer SDL PSP reserva texturas comunes STATIC/STREAMING en RAM del sistema; solo los targets usan VRAM. La reduccion de cache puede limitar RAM, pero la correlacion con el fallo de `ruta-3` no prueba el mecanismo. T-646 instrumenta lecturas directas de VRAM y memoria libre; falta capturarlas en PSP fisica. La configuracion actual completa 14/14 rutas en PPSSPP.

## Cómo se compila (PSn00bSDK no aplica: aquí es pspsdk/pspdev, 2026-09)

### Con Docker (lo que usa `platforms/psp/build.py`)

```
$ E:\Dev\renpy-console-project\.venv\Scripts\python.exe platforms\psp\build.py --trace
E:\Dev\renpy-console-wt\T-501-kilo\build\psp\EBOOT.PBP
```

- Imagen: `pspdev/pspdev@sha256:54895e6f5afb71b8f4f6915ee6d5023e1e087ca7afdf2dcb1d7a694a5233e45f`
  (pspdev/pspdev:latest, digest del 2026-08-08).
- El repo se monta en `/src` y `make -f /src/platforms/psp/Makefile` compila `engine/core`, `engine/app`,
  `engine/modules`, `games/snoot` y `platforms/sdl` con `psp-gcc` + SDL2 (`psp-pkg-config sdl2`), arma
  `build/psp/generated/game_config.h` y deja el `EBOOT.PBP` en `build/psp/`. Con `--trace` añade `-DVN_TRACE`.
- El `main` de la app es el del motor, así que no se enlaza `libSDL2main` (su `main` llamaría a `SDL_main`);
  `platforms/sdl/backend_sdl.c` define `PSP_MODULE_INFO` y `sce_newlib_stack_kb_size` (1 MB de pila para
  `user_main`, símbolo débil del `crt0` de pspsdk) bajo `#ifdef __PSP__`.
- `platforms/sdl` solo difiere de PC bajo `#ifdef __PSP__`: ventana 480×272 con los 320×240 del motor escalados a
  360×272 centrados, rutas por defecto `ms0:/PSP/GAME/SNOOT/DATA` (datos) y `.../SAVE` (partidas), `mkdir` POSIX,
  flush de stdout y sin `SDL_GameController`.

### El hola-mundo (referencia mínima)

```
$ MSYS_NO_PATHCONV=1 docker run --rm -v "E:/Dev/renpy-console-wt/T-501-kilo:/src" -w /src/platforms/psp/hello pspdev/pspdev@sha256:54895e6f5afb71b8f4f6915ee6d5023e1e087ca7afdf2dcb1d7a694a5233e45f make
```

(`MSYS_NO_PATHCONV=1` evita que Git Bash convierta `/src` en `C:/Program Files/Git/src`.)

Sin Docker, el mismo Makefile vale con el toolchain local, añadiendo `$(PSPSDK)/lib/build.mak`.

## Herramientas

- `pspdev/pspdev:latest`, GCC 15.2.0 + binutils 2.45 + Newlib 4.5.0 + gdb 17.1 + Python 3.12.13
  (`psp-gcc --version`, `psp-ld --version`, `psp-gdb --version`, `python3 --version`, agosto de 2026).
- SDL2 2.32.10 (`psp-pkg-config --modversion sdl2`, commit 67e1644). La biblioteca se deja precompilada en la
  imagen: `ccache` no sirve porque `CMakeLists.txt:23` de SDL2 hace un `return()` si `SDL2_DISABLE_SDL2MAIN` está
  activo y no permite rehacer solo los objetos. Además, `build.mak` define `PSPDEV=$(shell psp-config --pspdev-path)`
  y sus reglas tienen `:=`, así que se les puede pasar `PSPDEV=/ruta/otra` por línea de comandos.
- `psp-pkg-config --cflags --libs sdl2` y `include $(PSPSDK)/lib/build.mak` funcionan tal cual en una app nueva.

## Cómo se prueba (Console Test Lab)

```
$ E:\Dev\renpy-console-project\.venv\Scripts\python.exe -m tools.ctl run --target psp --scenario tests/scenarios/snoot-route-chapter_x2.yaml
```

Requisito: los datos del disco de PS1 en `build/ctl/ps1/disc/` (los deja
`python -m tools.ctl run --target ps1 --scenario tests/scenarios/snoot-smoke.yaml`).

`tools/ctl/psp.py` arma `build/ctl/psp/ms/PSP/GAME/SNOOT/` con el `EBOOT.PBP`, los datos del disco en `DATA/` y el
`AUTOTEST.BIN` del escenario, copia PPSSPP (`E:\snoot\ppsspp-1.20.4`) a `build/ctl/psp/ppsspp/`, corre el
emulador y saca `build/ctl/psp/trace.txt` de `build/ctl/psp/log.txt`.

### Opciones de PPSSPP usadas, con su fuente

- **Arrancar un `EBOOT.PBP` directo**: la ruta va como argumento sin opción. Fuente: `UI/NativeApp.cpp` de
  PPSSPP 1.20.4 ("This parameter should be a boot filename") y `Core/System.cpp` ("Booted %s..."); la guía
  oficial da por hecho el archivo que arranca un frontend
  (https://www.ppsspp.org/docs/reference/command-line, opción `--pause-menu-exit`).
- **`--log=FILE` y `--loglevel=N`**: escriben el log en un archivo y fijan su nivel; `N=4` es `LogLevel::LINFO`
  (`Common/Log.h`). Lo que el juego escribe por stdout/`printf` sale como `stdout: ...` porque `sceIoWrite` con
  fd 1 lo manda al log (`Core/HLE/sceIo.cpp`, `INFO_LOG(Log::Printf, ...)`). Fuentes:
  https://www.ppsspp.org/docs/reference/command-line y
  https://www.ppsspp.org/docs/troubleshooting/getting-log-output/
- **Carpeta como Memory Stick**: en 1.20.4 no existe `--memstick` (llega en 1.21; misma página de comandos). En
  Windows la carpeta sale de `installed.txt` junto al ejecutable (una ruta por línea) o, si no existe, de
  `<carpeta del ejecutable>/memstick` (código: `Windows/main.cpp`, `InitMemstickDirectory`; `ms0:` se monta sobre
  esa carpeta en `Core/HLE/sceIo.cpp`, `__IoInit`). El adapter copia el emulador dentro de `build/` y escribe
  `installed.txt` con la ruta de `build/ctl/psp/ms`.
- **Cerrar al terminar**: `--pause-menu-exit` solo cambia "Exit to menu" por "Exit" en el menú de pausa
  (`UI/PauseScreen.cpp`, `GamePauseScreen::OnExit`; la propia documentación avisa: "Before PPSSPP 1.21, only the
  pause menu choice exited"). Cuando el juego llama a `sceKernelExitGame`, PPSSPP escribe `SELF-POWERDOWN!`
  (`UI/EmuScreen.cpp`, `checkPowerDown`) y vuelve a su menú sin cerrar; el adapter espera esa marca y termina el
  proceso con `taskkill /PID <pid> /T /F`.

## Imágenes que no caben en una textura (T-629)

El renderer de PSP de SDL2 declara `max_texture_width/height = 512` (`video: renderer=PSP maxtex=512x512` en el log de
PPSSPP). Las panorámicas del guion no caben: `stairs` mide 1328×383 (1986 KBRGBA decodificados) y `fanglookback`
320×746. Subidas enteras, el cuadro de la panorámica costaba ~12 s en `video_flip`.

Lo que hace `platforms/sdl/img.c`, igual que `platforms/ps1/img.c:117-160`:

- `img_load` pregunta el tope a `SDL_GetRendererInfo` (no lo supone; con `VN_MAX_TEX` se puede forzar en PC para
  simular una consola chica, y 0 o software significa "sin límite" → no se usa la ventana).
- Lo que excede el tope va a `img_load_big`: los índices de **toda** la imagen se quedan en RAM (`BIG_BYTES` 512 KB por
  imagen, `BIG_RECS` 4 registros) y a la GPU solo sube la ventana de 320×180 que cae en pantalla.
- `img_draw_big` recalcula la esquina de la ventana cada cuadro; solo vuelve a subir cuando el paneo la mueve.
- Un registro **por imagen** (PS1 usa uno único): el cuadro 269 de ruta-1 precarga `stairs` y `fanglookback` juntas y
  con un solo buffer la primera dejaba de dibujarse en silencio.
- `img_forget()` suelta textura y registro antes de recargar una entrada de la caché. Sin eso, una entrada de `res.c`
  reutilizada dejaba el registro apuntando a otra imagen y `lz4_decode` escribía el tamaño nuevo en el búfer viejo
  (PPSSPP lo reportaba como `Bad memory access` hacia el evento 9200 de ruta-1).

## Ritmo: lo que costaba cada cuadro (medido en PPSSPP 1.20.4)

Tres cosas distintas, las tres en el backend SDL:

| Coste | Causa | Arreglo |
|---|---|---|
| ~6 s por cuadro en `SDL_RenderSetClipRect` | `video_flip` fijaba el recorte en las 21 capas; cada llamada vuelca la cola del renderer y el driver de PSP espera al GE | `apply_clip()` lo aplica solo cuando cambia (17 → 2 llamadas) |
| ~24 s de hueco entre cuadros | el callback de audio mezclaba XA y voces en `double` por muestra; la PSP no hace dobles en hardware y el hilo de audio dejaba sin CPU al `user_main` | posiciones y pasos en punto fijo 16.16 (`Voice.pos/frac`, `music_pos/music_sub`) |
| decenas de ms por carga de imagen | la paleta 15 bits → RGBA se convertía con tres divisiones enteras por píxel | tablilla de 256 entradas por imagen (`pal_lut`) |

Con eso ruta-1 pasa de 0,05 eventos/s a ~45 eventos/s (11248 eventos en ~9 min), que es el ritmo de las otras consolas
SDL. La panorámica se ve: `img: big 1328x383 (ventana 320x180, textura max 512)` en el log.

## PSP Go (T-631)

La PSP Go (N1000) no tiene UMD y monta su memoria interna de 16 GB en `ef0:`; `ms0:` es solo la ranura de tarjeta M2.
Un EBOOT con `ms0:/PSP/GAME/SNOOT/...` fijado no encuentra sus datos en un Go sin tarjeta. Por eso la raíz se resuelve
al arrancar (`SDL_TARGET_FIND_GAME_BASE` en `platforms/sdl/sdl_target.h`): se comprueba con `sceIoOpen` el archivo
`DATA/GAME.BIN` en `ms0:/PSP/GAME/SNOOT` y luego en `ef0:/PSP/GAME/SNOOT`. Una carpeta incompleta en `ms0:` no oculta
una instalacion completa en `ef0:`. Sobre la base valida van `DATA` (en `cd.c`) y `SAVE` (en `save.c`);
`audio.c` y `backend_sdl.c` leen por `cd_root()` para no mezclarse con la raíz del macro.

**Un solo `EBOOT.PBP` sirve para fat, slim y Go** — no hay build aparte. En el log de traza se ve la elección:
`cd: raiz ms0:/PSP/GAME/SNOOT/DATA`.

No verificable en emulador: PPSSPP 1.20.4 no conoce la ruta `ef0:` (la cadena no existe en el binario, `ms0:` sí) y su
ajuste de modelo solo ofrece PSP-1000 y PSP-2000/3000; la Go cae en el segundo grupo y siempre emula 64 MB de RAM.
Diferencias de la Go que afectan al port, para la prueba en hardware:

- almacenamiento `ef0:` (esto es lo que se cubrió con la sonda);
- **no tiene stick analógico** (solo cruceta): el chat del teléfono y el teclado del anuario se manejan con la cruceta
  y los botones, que es como ya funciona en PSP;
- misma pantalla 480×272 y mismos 64 MB de RAM que una 2000/3000, así que ni el vídeo ni `SDL_TARGET_RES_CACHE` cambian.

Falta: copiar el port a `ef0:/PSP/GAME/SNOOT/` en una Go real con CFW y comprobar arranque, guardado y música.

La prueba de host `tests/test_psp_game_path.py` comprueba selección de `ms0:`/`ef0:`, fallback si la carpeta de `ms0:`
no tiene `DATA/GAME.BIN`, prioridad de `ms0:` si ambas instalaciones son válidas y rechazo de rutas sin espacio
suficiente. Esto valida la función de selección, no el montaje de `ef0:` en firmware real.

Checklist para cerrar la verificación en hardware:

1. En una PSP-1000, instalar la carpeta `SNOOT` en `ms0:/PSP/GAME/`, iniciar el EBOOT release y comprobar el menú,
   controles, música y una partida guardada tras cerrar y abrir el juego.
2. En una PSP Go sin una instalación válida en `ms0:`, copiar la misma carpeta a
   `ef0:/PSP/GAME/SNOOT/`; comprobar arranque, audio, escena con paneo, guardado, reinicio y carga del guardado.
3. Confirmar que el guardado nuevo queda en `ef0:/PSP/GAME/SNOOT/SAVE/` y que una carpeta incompleta en `ms0:` no
   impide arrancar desde `ef0:`. Si ambas instalaciones contienen `DATA/GAME.BIN`, documentar cuál se eligió.

La aprobación requiere completar los tres pasos en la consola correspondiente; `PSPModel=1` de PPSSPP solo cubre el
presupuesto de memoria de 64 MB y no sustituye la prueba de una Go real.

## Observaciones del puerto

- `platforms/psp/hello/main.c` no define `PSP_MODULE_INFO`: lo aporta `libSDL2main`. Como aquí el `main` es el
  del motor, `platforms/sdl/backend_sdl.c` lo define bajo `#ifdef __PSP__` y el Makefile filtra `-lSDL2main`.
- `platforms/sdl/save.c` usa el `mkdir` de un argumento de MinGW; en PSP el de newlib es `mkdir(path, mode)`.
- En una PSP real el cable USB es para la Memory Stick (`usb_device`); para los periféricos va `usbhost0:`
  (`docs/psp/PR.md`, notas de limitaciones).
- PR descubierto tarde (entregable D20 de PS2, no está en main): `platforms/psp/hello/main.c` compila un
  `EBOOT.PBP` con SDL2 2.32.10 en la imagen de pspdev; ventana 480×272, fondo de color, botón para salir. Los
  datos de PS1 con nombres de 8.3 van bien en `ms0:`, pero la imagen `MUSIC.XA` (unos 200 MB) no cabe entera en
  la RAM de la PSP. El port nativo actual no la incluye: usa pistas OGG y efectos/UI PCM desde el fuente, documentado
  en T-639.
