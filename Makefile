# Makefile for req2flatpak

# This makefile provides entry points for linting, testing, etc.
# req2flatpak is easy to build since it is a plain python package,
# see `req2flatpak/docs/source/development.rst` for more information.


# The target names in this makefile are as expected by GNOME Builder,
# see `gnome-builder/src/plugins/make/`
# - the default target `make [-jN]` is called for building
# - make clean
# - make install
# - make run


.DEFAULT_GOAL := build

# prevent parallel execution
# note, this is needed because tools like GNOME Builder may pass -jN to make,
# but lint, test and docs should not overlap, especially because lint may
# edit and reformat files.
.NOTPARALLEL:

.PHONY: build
build: lint test docs

.PHONY: all
all: build

.PHONY: install
install:
	poetry install

.PHONY: clean
clean:
	rm -rf docs/build

ARGS ?=
.PHONY: run
run:
	poetry run req2flatpak $(ARGS)

.PHONY: lint
lint:
	poetry run pre-commit run --all-files

.PHONY: test
test:
	poetry run python3 -m unittest

.PHONY: test-offline
test-offline:
	REQ2FLATPAK_TEST_OFFLINE=1 poetry run python3 -m unittest -v

.PHONY: docs
docs:
	poetry run sphinx-build -v -b html docs/source docs/build/html

