# make           build build/oldman.nes
# make run       build and open in Mesen
# make test      build and check everything in headless Mesen
# make test-web  the page in docs/: a whole game in its emulator (needs node)
# make test-net  only the network: equal to the reference, and how fast
MESEN := tools/mesen/Mesen.app
ROM   := build/oldman.nes
OBJ   := $(addprefix build/,main.o talk.o brain.o weights.o)
INC   := src/nes.inc src/net.inc
AS    := ca65 -g -I src -I build --bin-include-dir build
NET   := scripts/compile_net.py scripts/oldman.py model/oldman.json

.PHONY: all run test test-net test-web web clean
.DELETE_ON_ERROR:
all: $(ROM)

build/assets.inc: scripts/build_assets.py assets/font.txt assets/art.txt
	python3 scripts/build_assets.py assets build

build/talk.inc: scripts/build_talk.py train/corpus.py | build/assets.inc
	python3 scripts/build_talk.py build

# The network: weights -> macros -> code, on its own first, so that its checksum can go
# into the program.
build/net.s: $(NET) | build/assets.inc
	python3 scripts/compile_net.py code build
build/net.bin: build/net.s src/net.inc
	$(AS) -o build/net.o build/net.s
	ld65 -C build/net.cfg -m build/net.map -o $@ build/net.o
build/weights.inc: build/net.bin
	python3 scripts/compile_net.py pack build

build/%.o: src/%.s $(INC) build/assets.inc build/talk.inc build/weights.inc
	$(AS) -l build/$*.lst -o $@ $<
build/net-test.o: tests/net_main.s $(INC) build/weights.inc
	$(AS) -o $@ $<

$(ROM): $(OBJ) src/unrom512.cfg
	ld65 -C src/unrom512.cfg -m build/oldman.map --dbgfile build/oldman.dbg -o $@ $(OBJ)
build/net-test.nes: build/net-test.o build/brain.o src/unrom512.cfg
	ld65 -C src/unrom512.cfg --dbgfile build/net-test.dbg -o $@ build/net-test.o build/brain.o

run: $(ROM)
	open -na "$(CURDIR)/$(MESEN)" --args "$(CURDIR)/$(ROM)"

test: $(ROM) test-net
	python3 tests/run.py

test-net: build/net-test.nes
	python3 tests/net.py

clean:
	rm -rf build

# The page to play on: docs/ is served by GitHub Pages.
web: $(ROM)
	cp $(ROM) docs/oldman.nes

test-web: web
	python3 tests/web.py
