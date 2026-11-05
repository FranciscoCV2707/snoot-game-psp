#pragma once
#include "text.h"

/* Interfaz de Snoot compuesta desde game/gui del original, solo en el perfil PSP. */
int snoot_psp_menu_draw(const char *page);
void snoot_psp_menu_release(void);
void snoot_psp_options_draw(int music_level, int sfx_level, int text_cps, int auto_forward, int cursor);
void snoot_psp_dialog_draw(const TextRun *run, const char *speaker, int r, int g, int b, int fade, int fade_max,
                           int with_text);
void snoot_psp_gallery_open(void);
int snoot_psp_gallery_update(const uint8_t *seen, int count);
void snoot_psp_gallery_draw(const uint8_t *seen, int count);
