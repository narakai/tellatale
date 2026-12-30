# make -C rpg         build build/figures.nes: every hero against every foe
# make -C rpg run     and open it in Mesen
# make -C rpg test-net    the network in 6502 against play.py, letter by letter, and how fast
# make -C rpg tale        build build/rpg/tale.nes: the second tale
# make -C rpg run-tale    and open it in Mesen
# make -C rpg test-rules  its rules alone, in many quick games
# make -C rpg test-sound  every song and sound, note by note
# make -C rpg test-tale   whole games against game.py and play.py, word by word
# make -C rpg web         copy it to docs/, the page to play on
# make -C rpg test-web    whole games in that page's own emulator (needs node)
# make -C rpg test    all pairs in headless Mesen, and the text game's own check
B   := ../build
ROM := $(B)/figures.nes

.PHONY: all run test test-net tale run-tale test-tale test-rules test-sound web test-web
.DELETE_ON_ERROR:
all: $(ROM)

$(B)/figures.inc: pack.py draw.py ../assets/font.txt
	mkdir -p $(B)
	python3 pack.py $@
$(ROM): figures.s figures.cfg $(B)/figures.inc ../src/nes.inc
	ca65 -g -I ../src -I $(B) -o $(B)/figures.o figures.s
	ld65 -C figures.cfg --dbgfile $(B)/figures.dbg -o $@ $(B)/figures.o

run: $(ROM)
	open -na "$(CURDIR)/../tools/mesen/Mesen.app" --args "$(abspath $(ROM))"

test: $(ROM)
	python3 test_figures.py
	python3 check.py

# The second tale: the network, on its own first.
N    := $(B)/rpg
RPG  := ca65 -g -I ../src -I rom -I $(N) --bin-include-dir $(N)
$(N)/net.s: rom/compile.py teller.json tale.py play.py people.py world.py ../scripts/compile_net.py ../scripts/oldman.py
	python3 rom/compile.py $(N)
$(N)/net.bin: $(N)/net.s ../src/net.inc rom/speak.inc
	$(RPG) -o $(N)/net.o $<
	ld65 -C $(N)/net.cfg -m $(N)/net.map -o $@ $(N)/net.o
$(N)/%.o: rom/%.s rom/speak.inc ../src/net.inc $(N)/net.bin
	$(RPG) -o $@ $<
$(N)/net-test.nes: $(N)/test_net.o $(N)/brain.o rom/tale.cfg
	ld65 -C rom/tale.cfg -m $(N)/net-test.map --dbgfile $(N)/net-test.dbg -o $@ $(N)/test_net.o $(N)/brain.o

test-net: $(N)/net-test.nes
	python3 rom/test_net.py

# And the whole game.
$(N)/data.inc: rom/data.py tale.py game.py people.py world.py ../scripts/build_assets.py rom/pictures.py
	python3 rom/data.py $(N)
$(N)/names.inc: $(N)/data.inc ;
$(N)/pictures.inc: rom/pictures.py draw.py people_art.py places.py title.py pack.py tale.py people.py world.py game.py ../scripts/build_assets.py ../assets/font.txt ../assets/art.txt
	python3 rom/pictures.py $(N)
$(N)/songs.inc: rom/music.py
	python3 rom/music.py $(N)
$(N)/tale.o $(N)/screen.o $(N)/scene.o $(N)/sound.o: $(N)/songs.inc $(N)/data.inc $(N)/pictures.inc $(N)/net.bin ../src/nes.inc
# screen.o first, then scene.o: the network's banks, then the pictures
$(N)/tale.nes: $(N)/screen.o $(N)/scene.o $(N)/sound.o $(N)/tale.o $(N)/brain.o rom/tale.cfg
	ld65 -C rom/tale.cfg -m $(N)/tale.map --dbgfile $(N)/tale.dbg -o $@ $(N)/screen.o $(N)/scene.o $(N)/sound.o $(N)/tale.o $(N)/brain.o

tale: $(N)/tale.nes
run-tale: $(N)/tale.nes
	open -na "$(CURDIR)/../tools/mesen/Mesen.app" --args "$(abspath $<)"
$(N)/fast.o: rom/screen.s $(N)/data.inc $(N)/pictures.inc $(N)/net.bin ../src/nes.inc
	$(RPG) -D FAST -o $@ $<
$(N)/rules.nes: $(N)/fast.o $(N)/scene.o $(N)/sound.o $(N)/tale.o $(N)/parrot.o rom/tale.cfg
	ld65 -C rom/tale.cfg -m $(N)/rules.map --dbgfile $(N)/rules.dbg -o $@ $(N)/fast.o $(N)/scene.o $(N)/sound.o $(N)/tale.o $(N)/parrot.o
test-rules: $(N)/rules.nes
	python3 rom/test_rules.py
test-tale: $(N)/tale.nes
	python3 rom/test_tale.py
test-sound: $(N)/tale.nes
	python3 rom/test_sound.py

# The page to play on: docs/ is served by GitHub Pages.
web: $(N)/tale.nes
	cp $< ../docs/tale.nes
test-web: web
	python3 rom/test_web.py
