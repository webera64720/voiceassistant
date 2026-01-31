PYTHON ?= python

.PHONY: run tray install package-mac

install:
	$(PYTHON) -m pip install -r requirements.txt

run:
	$(PYTHON) scripts/run_assistant.py

tray:
	$(PYTHON) scripts/run_tray.py

package-mac:
	pyinstaller --noconsole --name "VoiceAI" scripts/run_tray.py

