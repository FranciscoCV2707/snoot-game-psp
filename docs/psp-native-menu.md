# PSP / PSP Go desde el fuente original

## Corrección después del reporte del usuario

La validación inicial solo confirmó arranque y entradas inyectadas. No probó botones de PSP ni escuchó/comparó su
salida; por tanto no sustentaba afirmar que era jugable. El usuario detectó ambos fallos.

**Controles:** el backend PSP tenía desactivados joystick/gamecontroller y solo leía teclado SDL, que no representa
el mando de PSP. Ahora usa `sceCtrlSetSamplingMode(PSP_CTRL_MODE_ANALOG)` y `sceCtrlPeekBufferPositive`; cruceta,
Cross/Circle/Square/Triangle, Start/Select, gatillos y stick. Los gatillos PSP 0x100/0x200 se traducen a L1/R1 del motor.

**Audio:** el Tremor enlazado en el SDK devolvía PCM fuertemente recortado en este build. La captura inicial del
título tenía ~73 % de muestras cerca del límite y no coincidía con el OGG. Con Vorbisfile, la captura de ambos
canales coincide con el original (correlación mínima 0.999999999976) y el fragmento inicial tiene 0 % de saturación.
No se atribuye una causa interna a Tremor que no se haya investigado. El primer bloque se prepara antes de reproducir;
los dos sonidos de UI se decodifican una vez al inicio (almacenamiento limitado a un segundo por clip, asignación
según duración real) y ya no abren archivos al pulsar botones. El búfer de salida es de 2048 cuadros. En la prueba
TRACE completa: 795 callbacks, 1,628,160 cuadros de audio, máximo de callback 43 ms y 0 bloques fuera de su plazo.
La voz y mezcla siguen enteras; el decodificador Vorbisfile usa su implementación del SDK.

**Cadencia:** el renderer PSP se creaba sin VSync y dibujaba a cientos/miles de FPS en el título. Ahora solicita
`SDL_RENDERER_PRESENTVSYNC`; 58.6 FPS medidos en el título bajo el emulador, incluyendo carga de audio y diagnóstico.
Esto corrige el reloj de animaciones/pausas; no significa que toda escena alcance esa cadencia.

**Prueba nueva:** `python tools/profile/check_psp_playable.py`, con la API oficial `input.buttons.send` /
`input.analog.send` de PPSSPP 1.20.4. No se escribe AUTOTEST. Se lee la entrada a través del mismo sceCtrl que usa
el jugador, se comprueban los cambios de pantalla, el primer SAY, los gatillos y el stick. Se compara el WAV de
salida del emulador con el OGG mediante correlación tras alinear las muestras; no basta con que el archivo se abra.
`--release` repite navegación/audio/inicio de historia con el EBOOT final sin TRACE. Ambos pasan. La cadencia y
máscaras de botones se verifican en TRACE. Suite: 228 passed / 10 deselected; Ruff limpio.

Fuentes API revisadas: [PSPSDK ctrl](https://github.com/pspdev/pspsdk/blob/master/src/ctrl/pspctrl.h),
[entrada del debugger PPSSPP](https://github.com/hrydgard/ppsspp/blob/v1.20.4/Core/Debugger/WebSocket/InputSubscriber.cpp),
[VSync SDL PSP 2.32.10](https://github.com/libsdl-org/SDL/blob/release-2.32.10/src/render/psp/SDL_render_psp.c).

El EBOOT probado se instaló sobre el anterior, conservando SAVE y una copia del ejecutable previo en build.
El ZIP y la copia extraída también se actualizaron. Esto no certifica consola real, todas las rutas ni fidelidad
audiovisual completa. Inventario de funciones del menú: `psp-menu-audit.md`.
Las mediciones siguientes de 1,282 SAY/memoria y las capturas históricas pertenecen al build anterior; no validaban
la velocidad ni el audio. La batería PC de diálogos sigue siendo evidencia de lógica, no de jugabilidad PSP.

## Alcance actual

Primero PSP y PSP Go; español único y `persistent.lewd=True`. El juego se exporta directamente desde
`E:/snoot/snootgame/game`: guiones, traducción `tl/es`, imágenes, música y fuentes. No se leen recursos generados,
CD, XA o SPU del port de PS1. Vita sigue pendiente de este nuevo camino.

Se conserva el intérprete C y su ABI VNB. El parser, compilador y renderizador de recetas se adaptaron de las
herramientas del autor; la procedencia está en `tools/snoot_source/PROVENANCE.md`. Se reemplazó la conversión de
imágenes y el sistema de audio PSP. Esto no es un port del ejecutable de Ren'Py ni una reescritura total del motor.

## Datos y presentación

`python -m tools.snoot_source` produce `build/psp-data/DATA` y un manifiesto con hashes de los guiones fuente:

- 40 unidades de guion (incluida STORY), 707 imágenes numeradas de historia (I0001–I0707) y tablas propias de PSP.
- Imágenes desde recetas originales, altura de fondo 272, RGB565/RGBA4444 con tramado, escalado con alfa
  premultiplicado y compresión LZ4. Sin pasar por las imágenes de 320×180 con paleta del CD PS1.
- Menú compuesto del fondo, logo, botones, FallingSky y traducción originales. Conserva las cinco opciones del menú
  clásico: Comenzar, Continuar, Capítulos extra, Galería y Opciones. Crédito: «Port de PSP hecho por Pako Tako».
  No se añaden Extras/Ayuda/Acerca de ni Salir como filas adicionales.
- Caja de diálogo desde `textbox_long.png`/`textbox_no_hitch.png`, FallingSky 14 px, atlas 256×256 RGBA4444.
  Texto recompuesto con los avances enteros del atlas para que la medida coincida con el dibujo.
- 107 pistas OGG estéreo a 44.1 kHz y 72 efectos/UI PCM mono a 22.05 kHz; 79 OGG se copian byte por byte y
  WAV, mono y mezclas se adaptan fuera de la consola. Los manifiestos conservan hashes y procedencia. No hay XA/SPU.
- Streaming Vorbis mediante Vorbisfile en PSP y host. Búfer de 1024 cuadros por voz y salida de 2048,
  dos voces de música, cuatro ambientes, ocho efectos y una de UI. Volumen y rampas enteros, bucles, cola y
  fundido cruzado. Título con música y click/back originales. No se carga una canción completa en PCM.

El adapter PSP usa estos datos por defecto y rechaza perfiles ajenos. El generador histórico de perfiles delega
PSP al exportador nuevo antes de acceder a otros repos. Los builders admiten `SNOOT_SOURCE` para ubicar el original.
Los botones automáticos de PPSSPP se escriben en su Memory Stick, sin pisar el escenario del banco PC.

## Memoria y límites

PSP ejecuta a 333 MHz. La caché tiene 16 huecos para no expulsar sprites pequeños por un límite artificial de cuatro,
con una cota conservadora adicional de 4 MiB por bytes: bitmaps grandes y texturas con dimensiones redondeadas.
Eso **no mide VRAM ni RAM total**. El atlas actual usa 131,072 B de texels; driver y padding quedan aparte.
Para PSP, los bitmaps grandes (opacos y con alfa) se dividen en texturas estáticas de hasta 512×512, que evitan
actualizar texturas ya swizzleadas por el renderer GE. El resto de perfiles conserva la ventana dinámica de paneo.
La máscara `iris` y las escenas con varios aspersores quedan cubiertas por la batería de rutas. Los logs `heap:` de
PSP miden malloc, no toda la memoria.

Los resultados históricos atribuidos únicamente a los 2 MiB de VRAM no demuestran la causa exacta de los bloqueos:
SDL diferencia texturas normales y render targets. Las nuevas trazas separan el límite de caché y las asignaciones.

Auditoría de compilación del fuente original (2026-11-02): se volvieron a bajar las 39 unidades de guion; hubo cero errores y cero avisos de ATL no soportado. Los dos avisos fueron `webbrowser.open` (acción de PC ignorada) y la normalización del alias `fangshooter` en la galería. Esto demuestra que el compilador cubre el ATL encontrado en esta revisión, no que cada escena tenga fidelidad visual y sonora completa.

Guardado/carga tiene una comprobacion automatizada en `tools/profile/check_psp_save.py`: en PPSSPP con `PSPModel=0` y `PSPModel=1` (perfil aproximado de 64 MB de PSP Go), guardo la ranura 1 en capitulo 0/PC 22, la sobrescribio en PC 26 y restauro PC 26 desde Continuar tras reiniciar. Despues se invalido intencionalmente el checksum de la copia mas reciente; el juego recupero la copia alterna anterior y cargo PC 22. Se verificaron ambas estructuras SNS1 y sus checksums antes de la corrupcion. Cada ejecucion usa una Memory Stick aislada; esto no prueba `ef0:` en hardware real.

PPSSPP PSPModel=1 (perfil aproximado de memoria de 64 MB): `chapter_x1` a `chapter_x10` dieron `traces match`. `ruta-1` a `ruta-4` terminaron por AUTOTEST con el EBOOT release sin VN_TRACE, alcanzando `SELF-POWERDOWN!` sin mensajes `VM:`/`ERROR:` ni `DRAW_MISS` del juego. La corrida instrumentada de `ruta-1` se quedo sin eventos tras 9714 y aviso `Bad memory access` de PPSSPP. Para repetir los recorridos release: `python tools/profile/check_psp_release_route.py ruta-2 --model 1` (sustituir `ruta-2` por cualquier ruta). El resultado se guarda en `build/psp-release-<ruta>-model1/result.txt`. PSP Go fisica y `ef0:` real siguen pendientes.

Pendientes de verificación del port: completar variantes de pausa/notificaciones; comparar visual y auditivamente todas las escenas y efectos; medir RAM/VRAM en hardware PSP-1000/Go y probar instalación/guardado en `ef0:`. La galería reproduce el clip Fang Tail preconvertido a cuadros; no se decodifica WebM en la consola. Los canales de música Ren'Py se reducen a la abstracción del intérprete. PSP y PSP Go reales aún no se probaron.
## Evidencia nueva del 2026-11-02

- EBOOT compilado en Docker con la imagen pspdev fijada del repositorio, sin descargar SDK/emulador.
- Fuente completo exportado: 40 unidades, 718 imágenes, 179 OGG; errores de compilación: cero.
- Batería del perfil nuevo en PC: **14/14 PASS** frente a los diálogos de Ren'Py. Log `build/source-psp-routes.log`.
  Se repitió completa después de corregir la interferencia entre los AUTOTEST de PC y PSP.
- PPSSPP como PSP-1000, 32 MB, renderer software a resolución nativa: recorrido de **1,282 SAY**, sin ERROR VM
  ni DRAW_MISS registrados. Pico observado malloc **7,609,320 B**, arena 9,456,128 B. No certifica todas las rutas.
  Evidencia: `build/psp-source-chapter/trace.txt`, `log.txt`, `title.png`, `scene.png`, `later.png`.
- Lectura de capturas PSP corregida para sus formatos nativos (antes intercambiaba rojo y azul). Captura de título
  PSP frente al arte del menú: error medio RGB 2.414/255 por reducción a RGB565. El camino de capturas no sustituye
  la reemisión usada por las transiciones.
- Prueba C real de audio: señales OGG estéreo sintetizadas, mezcla, silencio por volumen, bucles, cola, ambientes,
  efectos y fundidos. No usa un decodificador falso. **228 passed, 10 deselected**; Ruff completo sin hallazgos.
- Navegación de menú, volumen y siete capturas verificadas en PC mediante `tools/profile/check_psp_menu.py`.

Se auditaron los 80 worktrees registrados de `E:/Dev/renpy-console-wt` por ascendencia Git. El trabajo relevante
PSP/Vita/assetpipe ya está integrado; lo no integrado corresponde al humo inicial y PS3/PS4. No se fusionó nada.

## Compilar, verificar e instalar

Desde la raíz del proyecto, con el original y las herramientas locales existentes:

```powershell
.\.venv\Scripts\python.exe -m tools.snoot_source
.\.venv\Scripts\python.exe platforms/psp/build.py
.\.venv\Scripts\python.exe -m tools.snoot_source.package
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check tools tests
$env:VN_SNAPSHOT_REPLAY = '1'
.\.venv\Scripts\python.exe tools/profile/sweep_profile.py psp pc
.\.venv\Scripts\python.exe tools/profile/check_psp_menu.py
```

`--skip-images` reutiliza las imágenes de una exportación propia anterior y comprueba que existan; para cambios
al arte o a las recetas se necesita regenerar sin esa opción. El audio reutiliza salidas solo si coinciden sus hashes.

Paquete: `dist/SnootGame-PSP-fuente-preview.zip`. Extraer `PSP/GAME/SNOOT` en la raíz de Memory Stick (`ms0:`) o
memoria interna de PSP Go (`ef0:`). Incluye EBOOT, DATA, LEEME, licencias originales y hashes; excluye AUTOTEST y
capturas. Un solo EBOOT para ambas, con detección de unidad ya existente. Es una vista previa para homebrew.

## Cierre del paquete — revisión de panorámicas y galería

EBOOT final sin TRACE ni flags experimentales: SHA-256
`8714a2b44f21dfae2ab1f923c59a60a879440dae09ce1579fb41a587242d02ba`.
ZIP: **153,857,978 bytes**, 1222 archivos con hash más LEEME y SHA256.json. Integridad ZIP y todos los hashes comprobados; el EBOOT del ZIP coincide con el probado. Log `build/psp-playable-release.log`.

Ese binario exacto pasó navegación PSP e inicio de historia con audio comparado con el OGG original en PPSSPP PSP-1000. La nueva batería de imagen verificó seis posiciones de panorámica y dos imágenes grandes simultáneas; la galería comprueba miniaturas, bloqueo, visor, zoom y cambio de categoría. Recorridos de diálogo: 14/14. En esa revisión previa, Animaciones aún era estática; el reproductor por cuadros se verificó en la sección de entrega actual.

El ZIP extraído también quedó instalado en `E:/snoot/ppsspp-1.20.4/memstick/PSP/GAME/SNOOT`. El EBOOT instalado tiene el mismo SHA-256 `8714a2b44f21dfae2ab1f923c59a60a879440dae09ce1579fb41a587242d02ba`. Se copiaron 1217 archivos del juego, sin AUTOTEST ni partidas guardadas. La prueba release de PPSSPP verifica botones, stick, gatillos, menú e inicio de historia; audio con correlación 0.999999999976 y 0 % de muestras saturadas. No es prueba en hardware PSP/Go real.

## Error al abrir fuera de la Memory Stick

El usuario recibió «Could not find executable ms0:/PSP/GAME/SNOOT/EBOOT.PBP». Su PPSSPP estaba navegando al ZIP
extraído en `dist`, mientras `E:/snoot/ppsspp-1.20.4/memstick/PSP/GAME/SNOOT` no existía. Se instaló allí el contenido
verificado del paquete (998 archivos), sin AUTOTEST y sin modificar partidas existentes. Se abrió ese EBOOT con el
PPSSPP del usuario y su configuración: menú original y audio confirmados. Log `build/psp-user-install-check.log`.
LEEME del ZIP actualizado; el ejecutable conserva el mismo hash. Para probar, abrir el EBOOT instalado en esa ruta.


## Corrección visual y galería — 2026-11-02

El fallo reportado en la escena de las escaleras provenía de actualizar como lineal una textura estática que el renderer PSP ya había swizzleado. Las ventanas de panorámica ahora son streaming y cada imagen grande mantiene su propia ventana. Seis vistas horizontales/verticales, incluida la carga simultánea de dos imágenes grandes, se compararon con el render de PC; desviación media RGB máxima 0.147/255. La máscara `iris` ahora se mosaica sin reducir su resolución. También se corrigieron sprites ausentes en la escena de aspersores mediante el presupuesto PSP de 16 bits.

La galería nueva conserva datos, orden, miniaturas y fondos originales: CG, Animaciones, Adicionales, Personajes y Fondos. Muestra doce miniaturas por página, cubiertas de desbloqueo, visor de imagen completa y zoom con desplazamiento. Prueba PPSSPP contra PC: ocho capturas con error medio inferior a 5/255, navegación de páginas/categorías y máscaras sin DRAW_MISS. El clip original de Animaciones se convierte al compilar en cuadros completos 480×270 a 23.976 fps para reproducirse sin decodificar VP9 en PSP. El verificador de PPSSPP confirmó 120 cuadros y cambio de imagen durante la reproducción.

Verificación final de la revisión anterior: 14/14 rutas del perfil PSP en PC, menú de cinco opciones y galería en PPSSPP, EBOOT con controles/entrada a historia/audio original (correlación 0.999999999976; 0 % saturación), 228 pruebas. Capturas en `build/psp-pan-check` y `build/psp-gallery-unlocked`; recorridos en `build/ctl/pc/traces-psp/`. La barrida actual de rutas completas en PPSSPP aún debe reportar su resultado por separado.

## PSP settings and current verification - 2026-11-02

La galeria Animaciones reproduce 120 cuadros completos de 480x270 a 23.976 fps. La prueba PPSSPP verifico avance de cuadro y ausencia de archivos faltantes.

Opciones guarda volumen, velocidad de texto (instantaneo, 20, 35, 50, 70 o 100 cps) y autoavance apagado o con retraso de 5, 10, 15, 20 o 30 segundos. `check_psp_options.py` cambio a 70 cps/15 s, verifico SAVE_OK, reinicio PPSSPP y confirmo que un segundo dialogo aparece tras 15 segundos sin entrada. La fuente define 50 cps y 15 s; partidas antiguas con bytes reservados en cero usan 50 cps y autoavance apagado.

El EBOOT release probado tiene SHA-256 `d93f7d91406427350d12659f19a1d108c43b83b88155181d8785f3965a6cf566`. ZIP de 161109486 bytes, SHA-256 `656067e4035ed9699a778f2efbf159a19eca9f76682d94b958610fc0e1ffa528`; CRC y hashes internos correctos. `check_psp_playable.py --release` pasa controles, historia y audio. `pytest`: 228 passed, 10 deselected; Ruff `tools tests`: limpio. La bateria completa de rutas PSP en PPSSPP ya dio 14/14 PASS, incluidas las rutas largas. PSP y PSP Go fisicas siguen pendientes.

## Seguimiento tecnico - 2026-11-02

Las coordenadas de pausa, guardado/carga, confirmacion, extras y galeria escalan desde el lienzo de 320x240; PS1 conserva los pixeles previos y el menu ilustrado PSP conserva su layout nativo. `check_psp_menu.py` verifico cinco capturas de menu y galeria.

Las panoramicas opacas del perfil PSP actualizan su ventana en RGB565. La estimacion del fondo escolar es ahora 2,811,104 bytes: bitmap de origen en RAM y ventana de textura con dimensiones redondeadas. La ventana RGBA32 previa estimaba 3,335,392 bytes. La prueba `check_psp_pan.py` compara seis encuadres y dos fondos grandes simultaneos; maximo 1.154/255 de error RGB medio. El binario previo dio 148-165/255 con el mismo fixture. Transparencias panoramicas conservan RGBA32.

T-646 no queda cerrado: el estimador cuenta buffers, pero PPSSPP no informa el uso real de VRAM de una PSP. T-647 queda abierto para capturas Vita y framebuffer fisico; las pantallas PSP de pausa, ranuras vacias/llenas, aviso y confirmacion ya se capturaron en el perfil 480x272. PSP y PSP Go fisicas siguen pendientes; las 14 rutas largas ya pasan en PPSSPP.

Paquete actualizado - 2026-11-02: EBOOT SHA-256 `a9c37c36c213d1f7d8a49d2d094e448ecd3d032074fea4ac62f224dfc2ee13a5`; ZIP 161109660 bytes, SHA-256 `d652e89e332a1be5e2b55e536936cdd22cfc303bb0ea6f5c9309d6236a35f8eb`. `check_psp_playable.py --release` pasa con controles, historia y audio original; el EBOOT del ZIP coincide byte por byte y el ZIP pasa CRC/SHA256. Instalados 1292 archivos en el Memory Stick de PPSSPP sin tocar SAVE.

Cierre de bateria PPSSPP - 2026-11-02: `tools/profile/sweep_profile.py psp psp` completo, 14/14 PASS, incluidas `ruta-1` a `ruta-4`; todas las trazas coinciden y el adaptador no encontro DRAW_MISS. La bateria correspondiente en PC con datos PSP tambien dio 14/14 PASS. Esto sustituye las notas anteriores que decian que el barrido PPSSPP seguia pendiente. El recorrido no certifica VRAM ni hardware PSP/Go.

Tras el barrido se reconstruyo el EBOOT release sin TRACE y se regenero el paquete. EBOOT `a9c37c36c213d1f7d8a49d2d094e448ecd3d032074fea4ac62f224dfc2ee13a5`; ZIP 161109660 bytes, SHA-256 `d652e89e332a1be5e2b55e536936cdd22cfc303bb0ea6f5c9309d6236a35f8eb`. `check_psp_playable.py --release` paso con la misma compilacion. Paquete instalado en PPSSPP sin tocar partidas.

Verificacion de pantallas de sistema PSP (perfil 480x272) - 2026-11-02: escenario de prueba desde la historia abre pausa, guardado, escribe una ranura y muestra confirmacion de sobrescritura. Capturas en `build/psp-system-layout-final/`: `pause.png`, `slots-empty.png`, `saved.png`, `pause-return.png`, `slots-filled.png`, `confirm.png`. Todas las imagenes miden 480x272 y su contenido visible queda dentro de la pantalla. Esto verifica el layout compartido en el renderer PC con el perfil PSP; no es captura del framebuffer fisico ni cierra la comparacion Vita. T-647 queda abierta para esos dos puntos.

## Reconstrucción del paquete - 2026-11-02

Se añadieron los ajustes de vista para teléfono, teclado, lienzo, créditos y tiras. El EBOOT release sin TRACE pasó `check_psp_playable.py --release`: controles, stick, menú e historia; correlación de audio 0.999999999976 y 0 % cerca de saturación. El ZIP reconstruido mide 161647677 bytes (SHA-256 `b8c45f1d7a23374d0fc1807c6911959b9dd16e00c97bda069d696619be456c74`); su EBOOT coincide con el archivo compilado (SHA-256 `7cf877decca3da0398ab9a15d2979946beba8e984e071da0424b85be3b2390fb`) y las 1299 entradas pasan CRC.

Esto sigue siendo una preview probada en PPSSPP. T-641 necesita comparativas de Vita y capturas completas de teléfono; PSP/PSP Go físicas, memoria real y `ef0:` también siguen pendientes.

## Audio fuente PCM/OGG en PSP - 2026-11-02

El disco PSP convierte por duración: música y audio de más de 10 s en OGG estéreo a 44100 Hz; efectos/UI de hasta 10 s en PCM s16le mono a 22050 Hz. Los PCM se transmiten desde disco y duplican muestras a 44100 Hz; UI se precarga. Total: 107 OGG y 72 PCM; sin XA/SPU. Datos: 166163548 bytes.

El backend pasó las pruebas host de OGG/PCM y el build PSP. PPSSPP pasó `chapter_x1`, `chapter_x2`, `ruta-1` y controles/historia/audio del release. Zip: 157218285 bytes, SHA-256 `19ebc8cd3631d81b08333a9a07b1878b4bf5894c72de9c6668783f7c2161e8a0`; EBOOT SHA-256 `78f18309e49123f4cb22ce849317113ba5752d565cf9fe0e7949a32e38d53e3d`.

La selección `ms0:`/`ef0:` y las raíces compartidas por datos/guardados tienen una prueba host, pero PSP Go física, `ef0:` real y memoria PSP real siguen pendientes.

La compilación Ren'Py también conserva el flag `<sync music>` al cambiar entre pistas normales. El escenario PSP `chapter_x9` ejercita stems y sincronización; trazas coinciden en PPSSPP, `late=0` en callbacks de audio. Prueba host `test_snoot_audio_sync.py` pasa.

## Paquete actual y chat del telefono - 2026-11-02

El chat del capitulo 4 usa el arte original sin rotulos ni barra de scroll superpuestos; al llegar arriba aparece el boton original Cerrar en espanol y X conserva la accion. `snoot-phone-scroll` pasa en renderer PC con perfil PSP y en PPSSPP. Capturas PSP 480x272 revisadas en `build/ctl/pc/phone_start.bmp`, `phone_mid.bmp`, `phone_top.bmp` y `phone_exit.bmp`; la lectura de framebuffer PPSSPP sigue sin servir para revision visual.

Paquete release desde el fuente: ZIP 157460226 bytes, SHA-256 `370bea9d43e8601f2515a62a71c1519b0d3bafad80c54ddec4defba5561aebd5`; 1304 entradas y CRC PASS. El EBOOT incluido coincide con `build/psp/EBOOT.PBP`, SHA-256 `00efc877eca8276c79764d45115075c6bcc7a7349e4408229b218307e2cdeb72`. PSP Go fisica, `ef0:` y PSP-1000 fisica siguen pendientes.


## Verificación de memoria y release - 2026-11-03

La caché de texturas PSP tiene un límite residente de 4 MiB (`SDL_TARGET_RES_BYTES`). Con 6 MiB, la traza de `ruta-1` en PPSSPP registró 1.291 `DRAW_MISS cause=decode`; los IMG1 examinados se descomprimen correctamente fuera de la consola. Con 4 MiB, el mismo escenario y emulador completaron 11.256 eventos, `traces match`, `SELF-POWERDOWN` y cero `DRAW_MISS`. También pasaron `ruta-3` (13.598 eventos) y `ruta-4` (12.621) con cero `DRAW_MISS`; `ruta-2` pasó con 4 MiB: 10.306 eventos, traza coincidente, salida normal y cero `DRAW_MISS`. Los diez capítulos también pasaron con 4 MiB, completando 14/14 recorridos PPSSPP sin `DRAW_MISS`.

El EBOOT release con este límite pasó `check_psp_playable.py --release`: controles, stick, menú, entrada a historia y audio (correlación >0.9999999999, 0 % clipping). SHA-256 EBOOT `b929917a6988699fab137837d6968dd1ac5ba2012ce959c8b6dcc34530422853`. ZIP: 157.041.788 bytes, SHA-256 `c87bf61698ace818e713b2d3539c3922dfaa8f521f703f78de4fbce94f98dbd0`; CRC, 1.291 hashes y EBOOT byte a byte verificados; 1.285 archivos DATA, sin AUTOTEST/TRACE. Suite: 242 passed, 10 deselected; Ruff `tools tests` PASS.

Sigue siendo una vista previa: faltan pruebas PSP/PSP Go reales, mediciones RAM/VRAM y `ef0:` en hardware, y validación visual completa del renderer acelerado.
