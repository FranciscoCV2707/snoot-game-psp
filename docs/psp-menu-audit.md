# Menú PSP: cinco opciones del port clásico

La pantalla de título mantiene las cinco opciones de la interfaz anterior: Comenzar, Continuar, Capítulos extra, Galería y Opciones. Usa el fondo, logo, botones y tipografía del juego original, exportados desde Ren’Py; no reutiliza el port de PS1. Idioma español e imágenes opcionales activadas según la configuración acordada.

| Opción | Comportamiento actual |
|---|---|
| Comenzar | Inicia la historia española. |
| Continuar | Carga la partida disponible mediante el sistema persistente del intérprete. |
| Capítulos extra | Abre la lista de capítulos extra existente. |
| Galería | Presenta categorías, miniaturas con bloqueo, visor de imágenes, cambio de imagen, zoom y desplazamiento. |
| Opciones | Volumen de música/efectos, velocidad de texto (instantáneo, 20, 35, 50, 70 o 100 cps) y autoavance (apagado, 5/10/15/20/30 s). |

La galería usa las categorías/orden y arte del original con controles adaptados a PSP. El clip original de Animaciones se reproduce con 120 cuadros completos preconvertidos a 23.976 fps, evitando decodificar VP9 en PSP. El idioma permanece en español y no se ofrecen opciones de ventana ni mods, que no aplican a esta versión.

En PPSSPP se recorrieron las cinco opciones, se verificó volumen y se compararon las páginas del menú y la galería con el perfil PC. El detalle de compatibilidad y sus límites está en `psp-native-menu.md`.

`tools/profile/check_psp_options.py` en PPSSPP probo 70 cps y 15 s, `SAVE_OK`, restauracion tras reinicio y avance al siguiente dialogo sin entrada. Controles: izquierda/derecha ajusta; X en Volver u O sale.

Nota de verificacion (2026-11-02): los seis encuadres de panoramica siguen correctos tras pasar la ventana opaca a RGB565; maximo 1.154/255 RGB medio. `check_psp_menu.py` verifica cinco capturas del menu/galeria y el release real probado vuelve a pasar controles, inicio y audio. Pendientes T-646/T-647 y consolas fisicas: no afirmar 100%.

Nota visual actualizada: `snoot_psp_options_draw()` ya no pinta la etiqueta fija `Español` debajo del panel. `check_psp_menu.py` y `check_psp_options.py` pasan; inspeccion visual de `build/psp-native-menu-check/options.png` confirma que no hay texto cortado.

Paquete actual: EBOOT SHA-256 `71b33dd1fda10efa102bec23b57f4b630a01354a4eb8841dc216c4898548ac48`; ZIP 157458117 bytes, SHA-256 `bfcd45d38a2076477a4601a66837d8cad35d6054c0336c52a778dae6b26e2b15`. `check_psp_playable.py --release` pasa, el ZIP pasa CRC y el EBOOT coincide; paquete instalado en PPSSPP sin modificar SAVE.

Bateria actualizada: 14/14 PASS en perfil PSP/PC y 14/14 PASS en PSP/PPSSPP, incluidas ruta-1..ruta-4; trazas coinciden y no hay DRAW_MISS. El paquete release se recompilo despues del sweep y se reinstalo: EBOOT `71b33dd1fda10efa102bec23b57f4b630a01354a4eb8841dc216c4898548ac48`; ZIP 157458117 bytes, SHA-256 `bfcd45d38a2076477a4601a66837d8cad35d6054c0336c52a778dae6b26e2b15`.

Pantallas de sistema: pausa, ranuras vacias, partida guardada y confirmacion de sobrescritura capturadas a 480x272 en `build/psp-system-layout-final/`; layout centrado y dentro de pantalla en el perfil PSP sobre PC. Quedan las capturas/medidas de Vita y la confirmacion con framebuffer PSP fisico.
