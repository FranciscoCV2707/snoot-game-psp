/* Sondeo directo del cargador de imagenes: dice si una id carga o no, sin depender de que la escena la muestre.
 * Se compila contra el mismo backend SDL que el juego (ver res_probe.py). Sirvio para medir el buffer de 180 KB de
 * res.c: con el techo viejo cargaban 3 de 14 ids y con la lectura en heap por tamano real, 14 de 14. */
#include "cd.h"
#include "res.h"
#include "video.h"
#include <stdio.h>
#include <stdlib.h>

/* Viven en main.c, que aqui no se enlaza. Ninguna esta en el camino del sondeo: solo hacen falta para enlazar los
 * modulos (credits/keyboard/strips) que las referencian. */
void draw_center(int y, const char *s, int r, int g, int b)
{
	(void)y;
	(void)s;
	(void)r;
	(void)g;
	(void)b;
}

void panel(void)
{
}

int main(int argc, char **argv)
{
	/* ids grandes del disco de perfil; se pueden pasar otras por linea de comandos */
	static const int dflt[] = {4, 6, 14, 77, 220, 229, 253, 255, 347, 619, 680, 1, 2, 3};
	int ids[64];
	int n = 0, ok = 0, i;

	for (i = 1; i < argc && n < (int)(sizeof(ids) / sizeof(ids[0])); i++)
		ids[n++] = atoi(argv[i]);
	if (!n) {
		for (i = 0; i < (int)(sizeof(dflt) / sizeof(dflt[0])); i++)
			ids[n++] = dflt[i];
	}

	video_init();
	if (cd_init() < 0)
		printf("cd_init fallo\n");
	printf("vista %dx%d (y=%d h=%d)\n", SCREEN_W, SCREEN_H, VIEW_Y, VIEW_H);
	for (i = 0; i < n; i++) {
		const Image *im = res_get(ids[i]);
		printf("id %5d -> %-8s", ids[i], im ? "CARGA" : "NO CARGA");
		if (im) {
			printf(" %dx%d", im->w, im->h);
			ok++;
		}
		printf("\n");
	}
	printf("%d de %d cargaron\n", ok, n);
	return 0;
}
