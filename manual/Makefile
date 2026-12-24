# Builds the user guides: build/cws100-guide-en.pdf, build/cws100-guide-de.pdf
# The version printed in the guides comes from `git describe` (tag vX.Y.Z).
VERSION ?= $(shell git describe --tags --always --dirty 2>/dev/null || echo dev)
LANGS   := en de
PDFS    := $(foreach l,$(LANGS),build/cws100-guide-$(l).pdf)

all: $(PDFS)

build/cws100-guide-%.pdf: manual-%.tex style.tex
	mkdir -p build
	latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir=build \
	  -jobname=cws100-guide-$* \
	  -usepretex='\def\manualversion{$(VERSION)}' $< >build/$*.out 2>&1 \
	  || (tail -30 build/$*.out; exit 1)

clean:
	rm -rf build

.PHONY: all clean
