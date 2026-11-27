# Third-party sources & distribution review
- PyMuPDF/MuPDF 1.26.7 — AGPLv3 or commercial: https://pymupdf.io/licensing ; source https://github.com/pymupdf/PyMuPDF
- Pillow — HPND: https://github.com/python-pillow/Pillow
- Python and Tcl/Tk — PSF / Tcl/Tk licenses: https://www.python.org/ and https://www.tcl-lang.org/
- Tesseract — Apache-2.0: https://github.com/tesseract-ocr/tesseract ; Windows binary contains further dependencies: preserve their notices and inspect distributor's terms.
- tessdata_best — Apache-2.0: https://github.com/tesseract-ocr/tessdata_best
- PyThaiTTS — Apache-2.0: https://github.com/PyThaiNLP/PyThaiTTS ; MakHamTTS model https://huggingface.co/pythainlp/MakHamTTS ; check model and transitive G2P/model notices and corresponding sources before distribution.
- PyInstaller — GPL with bootloader exception: https://pyinstaller.org/ ; Inno Setup — https://jrsoftware.org/
- Artwork: selected generated violet logo supplied in project assets; derived desktop icon.
- Build creates a Python license inventory and embeds app source. That inventory alone is not a legal compliance certification; before redistribution review exact installed dependencies, native libraries, fonts in bundled third-party software, licenses/attributions and corresponding source obligations. No proprietary government insignia is included.
- IBM Plex Sans Thai — SIL Open Font License 1.1; build fetches regular/bold font files and OFL.txt from https://github.com/google/fonts/tree/main/ofl/ibmplexsansthai. Font files are not included in the source download here. Runtime uses private registration on Windows; fallback if unavailable.
- Optional cloud AI: Google Gemini Developer API, user-provided key; review https://ai.google.dev/gemini-api/terms and pricing. Optional LibreOffice is installed separately; no binaries included.

- python-docx (MIT): https://github.com/python-openxml/python-docx ; openpyxl (MIT): https://openpyxl.readthedocs.io/ ; transitive dependencies appear in generated license inventory.
- Optional installation uses Windows Package Manager with explicit user confirmation. LibreOffice is not redistributed in this release.

### 0.4.0
pygame (LGPL; https://www.pygame.org/), used for local WAV playback. The build includes the installed dependency license inventory. Windows PowerShell scripts call built-in Windows .NET printing and speech services. Gemini Vision is optional cloud processing, governed by Google API terms. No additional cloud OCR vendor is bundled.
