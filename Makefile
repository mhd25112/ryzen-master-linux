.DEFAULT_GOAL := deb
PYTHON ?= /usr/bin/python3
export PYTHONNOUSERSITE := 1
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: deb test verify ui
deb:
	/usr/bin/python3 -I build.py

test:
	$(PYTHON) -m unittest discover -s tests -v

verify: deb
	/usr/bin/python3 -I tests/verify.py dist/*.deb

ui:
	QT_QPA_PLATFORM=xcb QT_QUICK_BACKEND=software QT_SCALE_FACTOR=1 xvfb-run -a -s '-screen 0 1680x1050x24' $(PYTHON) tests/ui.py /
