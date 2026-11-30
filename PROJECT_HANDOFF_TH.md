# อัปเดต v0.4.5 (30 พ.ย. 2569)

ดู RELEASE_045.md และ UX_AUDIT_50_TH.md สำหรับ hotfix ล่าสุดและข้อเสนอ UAT 50 บทบาท. ข้อมูลด้านล่างเป็นประวัติ v0.4.4.

# PDF REO Studio — เอกสารส่งต่อโปรเจกต์สำหรับพัฒนาต่อ

**วันที่:** 30 พฤศจิกายน 2569 (2026-11-30)  
**ซอร์สล่าสุดที่จัดทำ:** v0.4.4 Precision Annotation Tools — Beta  
**ฐานซอร์ส:** PDF_REO_Studio_v0.4.3_Unified_Update.zip (ตรวจไฟล์จริง)  
**เจ้าของโปรเจกต์:** ผู้ใช้ควบคุม Repository และการติดตั้งบน Windows เอง  
**Repository:** https://github.com/ErrorAerolanna/PDF-REO-Studio- (Private; มีขีดท้ายชื่อ)  
**สถานะเครื่องผู้ใช้:** เคย Build v0.1.0 หลังแก้ file lock สำเร็จ และเปิด v0.3.0 บน Windows ได้; มีรายงานทดสอบ UI รุ่น v0.4.x. ผู้ใช้แจ้งล่าสุดว่ายังไม่ได้ติดตั้ง v0.4.3 ณ ตอนแจ้งปัญหา Gemini; ไม่ทราบว่าได้ติดตั้งหลังจากนั้นหรือไม่. v0.4.4 เป็นซอร์สใหม่ ไม่ใช่ EXE ที่ผ่าน Windows CI แล้ว.

> วิธีใช้เอกสาร: แนบ Markdown นี้ **และ ZIP ซอร์สล่าสุด** ให้แชตใหม่ อ่านโค้ดจริงก่อนแก้ไข ห้ามอ้างว่าได้ทดสอบบน Windows หรือเรียกบริการจริงจากผล mock. แยกสิ่งที่ทำแล้วออกจากสิ่งที่เสนอ. ไม่ให้ผู้ใช้เริ่มโปรเจกต์ใหม่โดยไม่จำเป็น.

## 1. เป้าหมายและข้อกำหนดจากผู้ใช้

โปรแกรม Desktop สำหรับจัดการ PDF ครบวงจร ใช้เองและงานสำนักงานราชการไทย ชื่อ PDF REO Studio — Government Edition แบรนด์ Universal ไม่ฝังตราหน่วยงานเฉพาะ. Windows 10/11 x64, ไม่ต้องสมัครบัญชีสำหรับเครื่องมือ PDF. ใช้ไฟล์ในเครื่องเป็นหลัก, ให้ AI cloud เป็นทางเลือก. ผู้ใช้ต้องการ UI สวย ใช้ง่ายเทียบกับ iLovePDF และพฤติกรรมเครื่องมือคล้าย Photoshop ไม่ใช่ปุ่มข้อความล้วน; ต้องมีไอคอนสื่อความหมายจริง, ปรับได้ทั้ง Modern Dark/Light สีม่วง, IBM Plex Sans Thai, เมนูภาษาไทย/อังกฤษ, หน้าต่างและปุ่มไม่หลุดจอ. ต้องการ Setup.exe เดียวสำหรับส่วนหลัก ลดการติดตั้งแยก และรวมอัปเดตเป็นชุดเดียวแทนการให้ติดตั้งรุ่นย่อยบ่อย ๆ.

- โลโก้ที่เลือกเป็นเอกสาร PDF + ปากกา สีม่วงแทนฟ้า; Dashboard ใช้ภาพไอคอน 3D 16 แบบและไอคอนเส้นบน Ribbon; Desktop ใช้ไอคอนพื้นภายในสว่างและขอบม่วงเข้ม มุมโปร่งใส ไม่จางเมื่อย่อ. ใช้ assets เดิม ไม่เปลี่ยนแบรนด์โดยไม่มีคำขอ.
- ใช้งานภาษาไทยเป็นหลัก ต้องรองรับฟอนต์ไทย เลขไทย ชื่อคน/หน่วยงาน การตัดบรรทัดและวรรณยุกต์.
- ไม่ใช้ Ollama อีก: ผู้ใช้รายงานว่าหนักเครื่องและค้าง. ใช้ Gemini Developer API ผ่านอินเทอร์เน็ตเท่านั้นเมื่อผู้ใช้เปิดเอง; ไม่ฝังเว็บ Gemini หรือดึง cookie บัญชี. ไม่มี API Key ฝังในโค้ด.
- ปกป้องต้นฉบับ: Save as ใหม่, ตรวจผล render ก่อนเผยแพร่, ไม่ทับไฟล์โดยพลการ. ไม่ส่งหนังสือราชการลับหรือข้อมูลส่วนบุคคลเข้า AI ฟรี. การร่างเกษียนเป็นร่างสำหรับคนตรวจ ไม่ใช่อนุมัติ/ลงนามอัตโนมัติ.

## 2. ประวัติรุ่นและปัญหาที่ผู้ใช้รายงาน

| รุ่น | สาระหลักและสถานะ |
|---|---|
| 0.1.0 | PDF core/annotation รุ่นแรก; Windows build แรกติด WinError 32 เพราะ PDF เปิดค้างใน self-test; hotfix ปิด doc ก่อนลบ tempfile; รอบ #2 สำเร็จ Artifact 145 MB (ภาพจากผู้ใช้) |
| 0.2.0 | พรีวิวรวม/แยก, แทรกหน้า, scroll ต่อเนื่อง, แก้ note/move, OCR current, verified save, AI/ทะเบียน/บีบอัด/compare/Office |
| 0.2.1 | ไอคอน 3D, sidebar, hover, theme, dashboard scroll |
| 0.3.0 | Ribbon, Visual Page Manager, floating toolbar, loading, mascot, splash, dialogs, favorites, recovery, Word/Excel export; ผู้ใช้เปิดแอปได้จริง |
| 0.3.1 | เลิก Ollama, Gemini, icon desktop contrast, AI setup, ร่างตอบกลับ/ภาษาราชการ |
| 0.4.0 | OCR + reader workspace, Gemini Vision/Hybrid, audio controls, Print Studio, more tools, diagnostics |
| 0.4.1 | เลือก/ย้าย annotation หลายประเภท, แก้ note, resize 4 มุม |
| 0.4.2 | เสียงยาวเกิน 510 phonemes -> แบ่งช่วงและทยอยเล่น; Printer selector/default/resizable panel, Ctrl+P |
| 0.4.3 | ปุ่มวาง API key, Ctrl+V/Shift+Insert/คลิกขวา, สี entry ตามธีม, จำนวนอักษร, key memory-only |
| 0.4.4 | Precision preview, cursor ตาม tool, Shift constraints, Esc, keyboard tools, ghost preview, regression tests; ยังไม่ Build Windows |

ข้อร้องเรียนเดิม: Desktop ขาว/จาง, ไม่มีภาพพรีวิว, หมุนแล้วเมนูหาย, พรีวิวตรึงทีละหน้า, note เป็นไอคอนไม่เห็นข้อความ, ย้ายลายเซ็นไม่ได้, OCR ขอเปิดไฟล์อีก, อ่านเสียงไม่มีปุ่ม, extract ขอเซฟไฟล์โดยไม่แสดงข้อความ, save สำเนาหน้าขาว, OCR ไทยตกหล่น/เพี้ยนกว่า Google, Ctrl+P ไม่เปิด, printer ชื่อไม่ครบ, เสียงสร้างช้าและ Error 2731 phonemes max 510, API key วางไม่ได้/เปิด Gemini แล้วเตือนให้ตั้งค่า. มีการแก้ใน source ตามตาราง แต่ต้องยืนยันซ้ำบน Windows และเอกสารจริง. ไฟล์ `17082307.pdf` ที่เห็นในภาพไม่ได้แนบต้นฉบับให้ทดสอบ. ไม่ควรถือว่าปัญหาหายทั้งหมด.

## 3. สถาปัตยกรรมและโครงสร้างไฟล์จริง

ใช้ Python 3.12 x64 + Tkinter/ttk (ไม่ใช่ PySide6), PyMuPDF 1.26.7, Pillow, python-docx, openpyxl, pygame, PyThaiTTS (Full). PyInstaller onedir + Inno Setup 6. Tesseract OCR (tha/eng tessdata_best) และ IBM Plex Sans Thai ถูกเตรียมโดย Build. LibreOffice เป็น optional. Windows PowerShell เรียก .NET printing และ SAPI. Gemini ใช้ HTTP API ด้วย key ที่ผู้ใช้กรอก. 

```text
app.py                  BaseStudio, Studio, self-test, lifecycle, history
engine.py               PDF core, annotation, verified save, OCR, overlay
studio_upgrade.py       Upgrade mixin: editor, layout, Thai UI, AI, register, core tools
polish.py               Polish mixin: ribbon, floating toolbar, visual pages, settings, favorites, recovery
pro_engine.py           OCR modes, Gemini vision, audio/chunks, print layout, advanced PDF
pro_ui.py               Professional mixin: OCR reader, print, diagnostics, advanced tools
precision_tools.py      PrecisionTools mixin: cursor, live gesture, constraints, shortcuts
exports.py              PDF text->docx, table->xlsx
assets/                 logo, app.ico, desktop, dark variant, icons, Windows PS helpers
installer/build.ps1     requirements, tests, downloads, PyInstaller, frozen self-test, Inno
installer/PDF_REO_Studio.iss AppId/path/version/shortcut
.github/workflows/windows.yml GitHub Actions manual dispatch, core_only input
tests/                  pytest test_*.py + GUI smoke scripts
requirements.txt        core dependencies
requirements-full.txt   core + PyThaiTTS
README_TH.md            historical usage (some sections old)
RELEASE_030/040/...044.md version-specific notes
THIRD_PARTY.md, LICENSE distribution considerations
```

Method Resolution Order: `Studio(PrecisionTools, Professional, Polish, Upgrade, BaseStudio)`; avoid editing overridden methods in BaseStudio expecting UI to change. Editor callbacks `start/drag/end` chain across mixins. `Upgrade.render` creates vertical layout `_layout=(page,x,y,w,h)` in canvas coords; only nearby pages rendered via `_visible`; use canvasx/canvasy for scroll. PDF points are unrotated; convert with rotation_matrix/derotation_matrix. Do not use screen coordinates directly in PDF. `edit(fn)` takes snapshot + Undo/Redo, re-renders; `save_verified` compares reopened render fingerprint before committing. xref selection tied to current doc; after Undo doc object changes. Keep Tk calls on main thread, expensive PDF work in snapshot/background where appropriate; not sharing live doc across threads. Tests should check output artifacts not only no exception.

## 4. คู่มือผู้ใช้งาน — Dashboard / Sidebar

| เมนู | วิธีใช้ / ข้อจำกัด |
|---|---|
| หน้าหลัก | เลือกการ์ดเครื่องมือ; กดดาวเพื่อ Favorite; เลื่อนลงเพื่อดูเครื่องมือทั้งหมด |
| เปิด / แก้ไข PDF | เลือกไฟล์ PDF; หากมีรหัสต้องกรอกรหัสที่ทราบ; แถบซ้ายเลขหน้า, กลางพรีวิวต่อเนื่อง, ขวารายการ annotation; ซูม +/−, Fit, ค้นหา, หมุน ±90°, Ctrl+O |
| รวม PDF | เลือกหลายไฟล์, พรีวิว, เลื่อนลำดับ แล้ว Save เป็นไฟล์ใหม่; ตรวจผลหน้าทั้งหมด |
| แยก PDF | เลือกไฟล์/พรีวิว, กำหนดช่วงเช่น 1-3,5,7-9 หรือว่างเพื่อแยกทุกหน้า; เลือกโฟลเดอร์ปลายทาง; ไม่ทับไฟล์ที่มีอยู่ |
| จัดการหน้า | grid thumbnail แบบแบ่งชุด 20 หน้า; Ctrl+click เลือกหลายหน้า; ลากสลับ, หมุนซ้ำ, ลบ, แทรกหน้าว่างหรือ PDF; ตรวจลำดับก่อน Save |
| แปลงไฟล์ | รูป JPG/PNG ฯลฯ -> PDF, PDF -> PNG, PDF -> Word (ข้อความแก้ได้ ไม่คงเลย์เอาต์), PDF -> Excel (เฉพาะตารางตรวจพบ), Office -> PDF (LibreOffice ต้องมี); ตั้งค่าส่วนเสริม Office ผ่าน WinGet หรือเว็บทางการ |
| บีบอัด PDF | เลือกขนาดเป้าหมาย MB; ทดลองลดคุณภาพภาพและแจ้งผลตามจริง ไม่การันตีขนาด; ตรวจความคมและข้อความ/ลิงก์ก่อนใช้ |
| Batch | Optimize หลายไฟล์และแสดงรายการสำเร็จ/ล้มเหลว; ไม่ใช่ batch ทุกคำสั่ง |
| Compare | เปรียบเทียบข้อความสองไฟล์ ไม่ใช่ pixel/layout compare |
| ตราประทับ / ลายเซ็น | ตราข้อความราชการ สำเนาถูกต้อง ด่วน ฯลฯ, เพิ่มเลขหน้า, รูปลายเซ็นที่ได้รับอนุญาต, คลังรูป; ไม่ใช่ certificate signature |
| ความปลอดภัย | ตั้งรหัส AES-256, ปลดรหัสที่ทราบ, ลบ metadata พื้นฐาน; ไม่รับรอง sanitize ทั้งหมด |
| OCR / อ่านออกเสียง | ดูหัวข้อ 6 |
| ผู้ช่วย AI สารบรรณ | ดูหัวข้อ 7 |
| ทะเบียนหนังสือ | กรอกเลขรับ/ส่ง วันที่ เรื่อง เจ้าของงาน กำหนดเวลา สถานะ; จัดเก็บ SQLite ในเครื่อง/ส่งออก CSV; ไม่ใช่ระบบสารบรรณกลางหลายผู้ใช้ |
| พิมพ์เอกสาร | ดูหัวข้อ 8 |
| เครื่องมือเพิ่มเติม | ดูหัวข้อ 9 |
| ตั้งค่า | เปลี่ยนธีม, ภาษา th/en (ยังไม่ครบทุก dialog), Gemini model, continuous scrolling, กลุ่มงาน, recovery; สลับธีมได้จาก Sidebar |
| ตรวจสอบระบบ | ตรวจสถานะส่วนประกอบ/ฟอนต์/เครื่องพิมพ์/AI; ส่งออกรายงานไม่รวม key/เนื้อหา. การตรวจพบ dependency ไม่ได้แปลว่าฟังก์ชันทำงานได้จริง |

## 5. PDF Editor / Photoshop-like interaction

Ribbon: ไฟล์ (เปิด/บันทึก/ค้นหา/พิมพ์), คำอธิบาย (เครื่องมือวาด), จัดการหน้า (Visual Manager/หมุน/ลบ), อ่านและ AI (OCR/เสียง/Extract/เต็มจอ/AI). แถบสี 16 สี + Color picker, opacity (มีผลจริงหลักกับไฮไลต์), width (เส้นปากกา/กรอบ/ลูกศร; ขนาดข้อความอิงค่า width), เลขหน้าและ zoom. Ctrl+S เปิด Save As, Ctrl+Z Undo, Ctrl+Y Redo, Ctrl+P Print.

| เครื่องมือ | วิธีใช้ล่าสุด v0.4.4 |
|---|---|
| Select/Move (V) | คลิกวัตถุ; กรอบม่วง; ลากย้าย; ถ้าซ้อนเลือกจาก list ขวา; ลากจุดจับ 4 มุมของ REO note/text/image เพื่อ resize; พรีวิว ghost เมื่อรองรับ; เลือกพื้นที่ว่างด้วยการลากจะเปิด floating toolbar (highlight/underline/copy) |
| Pen (P) | เลือกสี/ความหนา; cursor ปากกาหรือ crosshair ตาม OS, มีวงขนาดปลายปากกา; กดค้างลากเขียน; เห็นเส้นจริงก่อนปล่อย; บันทึกเป็น Ink annotation |
| Highlight (H) | เลือกสี/opacity; ลากครอบพื้นที่ข้อความ; พรีวิวตาม quad ที่ engine เลือก; ถ้าไม่มีข้อความใช้พื้นที่สี่เหลี่ยม; ไม่ใช่ freehand highlighter บน scan; opacity พรีวิว stipple โดยประมาณ |
| Underline (U) / Strike (S) | ลากครอบข้อความ; แสดงเส้นใต้หรือขีดกลาง; PDF annotation ตามพื้นที่ ไม่ใช่การเลือกตัวอักษรแบบ word processor ทุกกรณี |
| Arrow (A) | ลากต้น->ปลาย; เห็นลูกศรระหว่างลาก; Shift ล็อกมุมทีละ 45°; รูปหัว preview กับ PDF จริงอาจต่างเล็กน้อย |
| Rectangle (R) / Ellipse (E) | ลากจากมุมหนึ่งไปอีกมุม; วงรี/กรอบแสดงจริง; Shift = จัตุรัส/วงกลม; สีและความหนาตามแถบเครื่องมือ |
| Note (N) / Text (T) | ลากกรอบหรือคลิกเพื่อวางขนาดเริ่มต้น; พิมพ์หลายบรรทัด; Note กล่องเหลือง; ดับเบิลคลิกใน Select เพื่อแก้; ย้าย/resize ได้; PDF Stamp appearance ไม่ใช่ข้อความเดิมของ PDF |
| Image/Sign | เลือกรูปหรือคลังลายเซ็น; ลากกำหนดกรอบ; Select ย้าย/resize (อาจเสียสัดส่วน); ไม่รับรองการลงนามดิจิทัล |
| Redact | ลากพื้นที่; ยืนยันการลบข้อมูลถาวร; พรีวิวทึบ; ไม่ใช่การทับกรอบดำเฉย ๆ; ตรวจผลก่อนเผยแพร่ |
| Delete Markup (D) | คลิกวัตถุหรือเลือกจากรายการขวาแล้วลบ; ไม่ใช่ยางลบ pixel |

ปุ่มลัดตัวอักษรใช้เมื่อ canvas ได้ focus และใช้แป้นอังกฤษ ไม่ใช้ขณะพิมพ์ใน dialog. Esc ยกเลิก gesture ก่อนปล่อยเมาส์; การลากไม่แก้ PDF จนปล่อย. พิกัดถูกจำกัดภายในหน้าที่เริ่มลาก. ยังไม่มี layers, brush presets, fill, transform/rotate ทุก annotation, crop handle, multi-select annotation, full WYSIWYG text edit. Preview กับผลจริงบางชนิดแตกต่างได้; ทดสอบกับ PDF ที่หมุนและ zoom หลายระดับ. PDF Redact แล้วไม่สามารถเลือกย้ายรอยปกปิดเหมือน annotation ธรรมดาได้. Save as ใหม่และตรวจภาพ; สำเนา editor ไม่เข้ารหัสตามคำเตือนเดิม ตั้งรหัสใหม่หากจำเป็น. Recovery ทุก 30 วินาทีเมื่อเปิดเอง ไม่เข้ารหัส ปิดไว้เป็นค่าเริ่มต้น.

## 6. OCR และ Reader

หน้าต่าง Smart OCR & Reader: ซ้ายภาพต้นฉบับ/เปลี่ยนหน้า, ขวาข้อความแก้ไขได้, ด้านบน engine/DPI/lang/rotation/sharpen/pages, ด้านล่าง player/export. เลือก `Current` / `All` / `1-3,5`. DPI 150–600; เริ่ม 300; 400 สำหรับตัวเล็ก; ภาพเอียงหมุนเองก่อน OCR. Offline Quality ลอง 2 page segmentation modes และเลือกผลตาม heuristic/confidence (ไม่ใช่ความถูกต้องจริง). Offline Auto/Block/Sparse. Gemini Vision ส่งภาพต้นฉบับผ่าน API หลังยืนยัน; Hybrid แสดงผล Gemini และ offline ทางเลือก ไม่ผสานเอง. ตรวจชื่อ เลข วันที่ ย่อหน้า วรรณยุกต์. `ผลทางเลือก` ดูผลอื่น; Copy/TXT/Word ส่งออกข้อความที่ตรวจแก้; Searchable PDF ใช้ Tesseract จากภาพ (ไม่ใช้ข้อความ Gemini/แก้ไข) และ raster ทำให้ลิงก์/ฟอร์ม/ลายเซ็นเดิมเสียได้.

Reader เปิดแล้ว OCR หน้าปัจจุบัน; ตรวจข้อความก่อนกด เล่น/ต่อ; เลือก Bundled Thai (PyThaiTTS) หรือ Windows Thai (ต้องมีเสียงไทยที่ SAPI พบ), Speed, Volume, Pause, Stop, WAV และทดสอบเสียง. ใช้ pygame. แบ่งข้อความเริ่ม 120 อักขระและ retry แบ่งย่อยเมื่อเกิน 510 phonemes; เล่นช่วงแรกเมื่อพร้อมและสร้างช่วงถัดไป; หยุดอาจรอช่วงที่กำลังสังเคราะห์จบ. สร้าง WAV รวมทุกช่วง. Bundled speed ปรับ sampling rate จึงเปลี่ยน pitch. ยังไม่มี MP3, seek, sync highlight. ไม่ได้ยืนยันเสียงผ่านอุปกรณ์จริง Windows. ถ้าเสียงไม่มา ให้ดูสถานะ/Diagnostics และลอง Windows Thai; ไม่ให้ fallback เป็นอังกฤษเงียบ ๆ.

## 7. Gemini / AI เกษียนหนังสือ

1. เข้า Settings -> Gemini AI Setup หรือ AI Setup ใน OCR. สร้าง key ที่ https://aistudio.google.com/apikey. ใช้ Free Tier หากมีและไม่เปิด billing โดยไม่ต้องการ. ไม่ส่ง key มาในแชต/GitHub/รายงาน. รุ่นนี้เก็บ key ใน RAM เท่านั้น ต้องกรอกใหม่หลังปิดโปรแกรม.
2. กดวาง API Key (0.4.3+), ตรวจจำนวนอักขระ, เลือก model ID ค่าเดิม `gemini-3.1-flash-lite` (ตรวจ availability กับบัญชีจริง ไม่รับรองโควตา), ติ๊กเปิด Cloud AI สำหรับเซสชันนี้, Test connection, กด Apply. ถ้าไม่ติ๊ก Apply จะไม่เปิด AI; ข้อความเตือนใน OCR ไม่ใช่การยืนยันว่า key ผิด. ผล confidence บรรทัดล่างเป็น Tesseract ไม่ใช่ Gemini.
3. เปิด PDF -> ผู้ช่วย AI สารบรรณ -> อ่านข้อความทุกหน้า/หน้าปัจจุบัน/OCR ตามหน้าต่าง -> สรุป, ร่างเกษียน, ดึงข้อมูล, ถาม AI, ร่างหนังสือตอบกลับ, ปรับภาษาราชการ. ข้อความ AI office จำกัด context ตามโค้ด (เดิม 24,000 chars); ตรวจหน้าอ้างอิงและข้อมูลที่ขาด. กำหนดกลุ่มงานใน Settings. แม่แบบไม่ใช้ AI ใช้ได้ offline. แก้ร่างก่อนนำไปวางบน PDF; ผู้มีอำนาจลงนามเอง.
4. Cloud AI ต้องยืนยันทุกครั้งก่อนส่งข้อมูล. ห้ามข้อมูลลับ/ส่วนบุคคล/เอกสารไม่ได้รับอนุญาตไป Cloud โดยเฉพาะ free tier; https://ai.google.dev/gemini-api/terms และ https://ai.google.dev/gemini-api/docs/pricing. ไม่ใช้เว็บ Gemini แบบ automation ล็อกอินแทน API. ไม่มี Ollama.

งานต่อยอด: secure opt-in key store ด้วย Windows Credential Manager/DPAPI, ป้ายสถานะ connected/not connected, auto prompt setup เมื่อเลือก Vision, แยก 401/403/429/404/model unavailable, timeout/retry ที่เหมาะสม, redacted log, ไม่ silently fallback; ทดสอบ real key ของผู้ใช้โดยไม่เก็บ secret. แผนนี้ยังไม่ได้ทำใน 0.4.4.

## 8. Print Studio

เปิดจาก Sidebar, File Ribbon หรือ Ctrl+P ในหน้าต่างหลัก. เลือกเครื่องพิมพ์ที่ Windows ตรวจพบ (แสดงชื่อเต็มและ default); OneNote/Fax/XPS/Print to PDF เป็นเสมือน ใช้ export ตาม preview แทน. ตั้งกระดาษ A3/A4/A5/Letter/Legal, Portrait/Landscape, All/Current/ช่วงหน้า, Copies, margin mm, 1/2/4/6/9/16 N-up, Fit/Actual/Shrink, odd/even, reverse, grayscale, print annotations, simplex/duplex (driver รองรับ). ลากเส้นแบ่งเพื่อขยายแผงซ้าย/scroll. อัปเดตพรีวิว, เปลี่ยนแผ่น, Print หรือ Save PDF ตามพรีวิว (raster 300 DPI). Driver อาจจำกัดขอบ/กระดาษ/duplex; Actual อาจตัดขอบ. ยังไม่รองรับ booklet, driver properties dialog, print real test ยังไม่ยืนยัน. ถ้าไม่พบ printer ให้ตรวจ Settings > Printers & scanners, driver/network และ Diagnostic. ปุ่มลัด Windows ภาษาไทยต้องทดสอบจริง.

## 9. More tools และข้อจำกัด

Create PDF เปล่า, Crop ขอบเท่ากันสี่ด้าน (ไม่ใช่ redaction), Replace หน้าจาก PDF อื่น, Extract embedded images, Flatten annotation/widget, Scan Cleaner สร้าง PDF ภาพขาวดำ, Bookmarks ขั้นพื้นฐาน, AcroForm text fields (ไม่รองรับ XFA หรือฟอนต์ทุกชนิด). Presentation full screen. Favorite/recovery ใน settings. ไม่มี PDF/A, ลายเซ็น certificate, WIA Scan to PDF, multi-tab, split view, resize paper แบบทั่วไป, TOC/links advanced, Google Vision/PaddleOCR, OCR ROI/deskew/orientation อัตโนมัติ, OCR ตารางขั้นสูง, full localization, true PDF-to-Office layout, AI translate/privacy inspector เต็มรูปแบบ. แผนเหล่านี้ไม่ใช่ฟังก์ชันพร้อมใช้.

## 10. Build, ติดตั้ง, อัปเดต

- ใช้ repository Private เดิม branch main. แตก ZIP รุ่นล่าสุด; อัปโหลดไฟล์ด้านในระดับ root ไม่ใช่ ZIP หรือโฟลเดอร์ครอบ. ตรวจ `precision_tools.py`, `app.py`, `engine.py`, `installer/build.ps1`, `.iss`, `tests/` และ assets. โฟลเดอร์จุดอาจไม่ถูกอัปโหลดผ่านเว็บ; workflow เดิมใช้ได้. อย่าเอา API key, DB, ลายเซ็น, เอกสารราชการ หรือ recovery เข้า repo.
- Commit `Upgrade v0.4.4 Precision Tools`, Actions -> Build Windows installer -> Run workflow -> main -> ไม่ติ๊ก Core-only. ไม่ใช้ Re-run jobs ของ commit เก่า. Workflow runs-on windows-2022; checkout/setup Python 3.12; Inno; build.ps1; artifact PDF-REO-Studio-Windows. ตรวจ GitHub quota/billing และคำเตือน action runtime.
- หากเขียว ดาวน์โหลด Artifact -> แตก ZIP -> `PDF_REO_Studio_0.4.4_Setup_x64_full.exe` (ชื่อที่ installer กำหนด). ปิดแอปก่อนติดตั้งทับ (AppId เดิม `{6A88E356-947E-4DE9-8E47-49E8DB0D8443}`; per-user `%LOCALAPPDATA%\Programs\PDF REO Studio`). เลือก Desktop shortcut. ไม่ต้องถอนเวอร์ชันเดิม; สำรองข้อมูลก่อน. EXE ยังไม่ code signed.
- หากแดง เปิด Build and smoke test log ข้อผิดพลาดแรกและท้าย; ไม่ข้าม self-test เพื่อให้เขียว. WinError 32 เดิมแก้ด้วย close doc ก่อน cleanup. อย่ากด Run หลายครั้งจนสิ้นโควตา. บนเครื่อง Build เองต้อง Python 3.12 x64/Inno Setup 6; `BUILD_WINDOWS.bat`; `RUN_DEV.bat` เปิด dev. ผู้ใช้ปลายทางไม่ต้องลง Python สำหรับ PDF Full installer. LibreOffice optional; Gemini ใช้ key เดิม; ไม่ต้อง Ollama.
- การทดสอบ: `python -m pytest -q tests`; `python app.py --self-test core log.txt`; Linux GUI `xvfb-run -a python tests/gui_precision_smoke.py`; `tests/gui_annotation_smoke.py`; `tests/gui_clipboard_smoke.py`, `gui_gemini_smoke.py`, `gui_pro_smoke.py`, `gui_smoke.py`. Full frozen self-test อยู่ใน build.ps1. ณ v0.4.4 ทดสอบ pytest 47/47, GUI precision + annotation และ core ผ่าน Linux; ยังไม่ได้ทดสอบ Full Build/เสียงจริง/Gemini API จริง/driver Windows รอบนี้. mock ไม่ใช่ real integration.

## 11. แผนพัฒนาต่อและ Acceptance criteria

1. แก้ UX เครื่องมือให้สมจริงต่อ: alpha preview จริง, cursor art ตาม tool, freehand highlighter แยกจาก text highlight, smooth pen pressure ถ้าอุปกรณ์รองรับ, fill/stroke, handles/resize shapes/rotate, multi-select, properties panel, snap/align, hand/pan, keyboard shortcuts, zoom ที่ cursor, ไม่ทำให้ PDF ค้าง. ต้องทดสอบระหว่างลากก่อน release และหลัง save ในทุก rotation.
2. ความเสถียร: regression save/reopen all pages, วัตถุไม่หาย, PDF แปลก/ใหญ่/เข้ารหัส, หน้า crop/rotation 0/90/180/270, restore, RAM bounds, worker cancel, font fallback, windows DPI 100/125/150%, ขนาดหน้าจอ 1024x768/1280x800, modal keyboard. เก็บ original ไว้.
3. OCR: benchmark กับเอกสารไม่อ่อนไหว 2–3 ชุดและข้อความจริงจาก Google Docs, วัด CER/WER และการตกบรรทัด, ทดสอบ mixed Thai/English/เลขไทย/ตาราง, deskew/ROI/auto orientation, PaddleOCR เฉพาะเมื่อ resource budget ผ่าน, Gemini Vision real API opt-in. ไม่เรียก confidence ว่า accuracy.
4. เสียง: ทดสอบ long text จริง + pause/resume/stop/WAV/speed + actual speaker; cache ช่วงเสียงและจัดการ memory, MP3/seek/sync highlight ภายหลัง. ไม่เพิ่มโมเดล LLM local.
5. พิมพ์: Ctrl+P ไทย/อังกฤษ, default printer, driver ที่ใช้จริง, duplex, N-up, margins, annotation, booklet/driver properties. เปรียบเทียบพรีวิวกับผลกระดาษจริง. 
6. AI settings UX และสารบรรณ: credential storage opt-in, status, citation verification, ไม่ fabricate dates/names, templates/timestamps, permissions/logging ที่เหมาะกับงานราชการ. ไม่ใช้ cloud โดยปริยาย. 
7. เครื่องมือที่ขาด (multi-tab, split view, Scan to PDF, PDF/A, digital signature, full localization) จัดลำดับหลัง core stable. ตรวจ license AGPLv3/commercial และ dependencies ก่อน redistribution; source.zip/notice ไม่ใช่หลักฐาน compliance ครบถ้วน. 
8. Release automation: เพิ่ม explicit tag/manual publish -> build -> tests -> SHA256 -> GitHub Releases (Private ยังจำกัดสิทธิ์). ไม่เผยแพร่ทุก commit โดยอัตโนมัติจนเจ้าของอนุมัติ. Website static docs/download เป็นคนละเรื่องกับ desktop runtime. Pages ฟรีทั่วไปต้อง Public repo; Private ใช้แพ็กเกจรองรับ; แยก repo เว็บไซต์ที่ไม่มีข้อมูลราชการ. ไม่ใส่ secrets ลง HTML/JS. หากเว็บไซต์จริงใช้ CMS/FTP/SFTP/SSH ต้องระบุ provider และ path ก่อนสร้าง workflow. ลิงก์แชร์แชต https://chatgpt.com/share/6b0c726d-c094-83ec-b863-6bda2c610276 เปิดได้เพียง title ในการตรวจครั้งนี้ จึงยังไม่ทราบ workflow เว็บจริง.

## 12. Prompt สำหรับเปิดแชตใหม่

> คุณคือ Senior Python Desktop / PDF engineer พัฒนา PDF REO Studio ต่อจาก ZIP ล่าสุดโดยอ่าน PROJECT_HANDOFF_TH.md และซอร์สจริงก่อน. รักษา MRO, แบรนด์สีม่วง, Windows 10/11 x64, UI ไทย/อังกฤษ, ไม่ใช้ Ollama, ไม่เก็บ API Key โดยพลการ, ไม่ทำข้อมูลราชการออกนอกเครื่องโดยไม่มีการยืนยัน. แก้ bug ที่แจ้งโดยมี regression test และคงฟังก์ชันเดิม. อย่าส่ง mockup แทนโปรแกรมจริง. จัดทำ Unified Update ZIP พร้อม release notes, test results ที่แยก Linux/mock/Windows actual และขั้นตอน GitHub Build. ห้ามกล่าวว่า Build/Deploy/ทดสอบจริงสำเร็จหากยังไม่ได้ทำ. ไม่ต้องให้ฉันติดตั้งหลายรุ่นย่อย. หากจะปรับ website ให้แยกโปรเจกต์จาก PDF และตรวจ hosting ก่อน. งานล่าสุดที่ต้องต่อยอด: [ใส่รายละเอียด/ภาพปัญหาใหม่].

## แหล่งอ้างอิง

ซอร์ส ZIP v0.4.3 และ v0.4.4 ที่แนบ, README_TH.md (ข้อมูลประวัติ), RELEASE_030/040/041/042/043/044.md, THIRD_PARTY.md; ข้อมูลการทดสอบและภาพ Windows จากแชตเดิม. GitHub Pages: https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site ; Actions: https://docs.github.com/en/get-started/start-your-journey/deploying-your-website-automatically ; Agent Skills: https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills ; PyMuPDF licensing: https://pymupdf.io/licensing .
