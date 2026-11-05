TARGET = snoot
SRC = /src
OUT = /src/build/psp

PSPSDK := $(shell psp-config --pspsdk-path)
PSPDEV := $(shell psp-config --pspdev-path)

PSP_EBOOT_TITLE = Snoot Game
PSP_EBOOT_ICON = $(OUT)/ICON0.PNG
PSP_EBOOT_PIC1 = $(OUT)/PIC1.PNG

SRCS = $(wildcard $(SRC)/engine/core/*.c) \
       $(wildcard $(SRC)/engine/app/*.c) \
       $(wildcard $(SRC)/engine/modules/*.c) \
       $(wildcard $(SRC)/games/snoot/*.c) \
       $(wildcard $(SRC)/platforms/sdl/*.c)
OBJS = $(patsubst $(SRC)/%.c,$(OUT)/obj/%.o,$(SRCS))

CFLAGS += -std=c99 -Wall -Wextra -Wno-unused-parameter -pedantic -O2 -MMD -MP
CFLAGS += -I$(SRC)/engine/core -I$(SRC)/engine/platform -I$(SRC)/engine/app \
          -I$(SRC)/engine/modules -I$(SRC)/games/snoot -I$(SRC)/platforms/sdl \
          -I$(OUT)/generated
CFLAGS += $(shell psp-pkg-config --cflags sdl2)
LIBS += $(filter-out -lSDL2main,$(shell psp-pkg-config --libs sdl2))
LIBS += -lvorbisfile -lvorbis -logg
# El perfil de la consola entra por aqui (platforms/psp/build.py --profile): view_flags + presentation_flags.
# Se usa una variable aparte porque pasar CFLAGS= en la linea de make anularia las de arriba.
CFLAGS += $(EXTRA_CFLAGS)

ifeq ($(VN_TRACE),1)
CFLAGS += -DVN_TRACE
endif

include $(PSPSDK)/lib/build.mak
-include $(OBJS:.o=.d)

all: $(PSP_EBOOT)
$(PSP_EBOOT): $(OUT)/ICON0.PNG $(OUT)/PIC1.PNG

$(OUT)/obj/%.o: $(SRC)/%.c
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -c -o $@ $<
