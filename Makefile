PYTHON ?= python3

.PHONY: all build check test serve clean

all: test build check

build:
	$(PYTHON) build.py

check:
	$(PYTHON) build.py --check

test:
	$(PYTHON) -m unittest discover -s tests -v

serve: build
	$(PYTHON) -m http.server 8000 --directory _site

clean:
	rm -rf _site
