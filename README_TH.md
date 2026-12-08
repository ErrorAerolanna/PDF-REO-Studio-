# รุ่นล่าสุด v0.5.0 — Rich Text Note/Text, All-Menu Upgrade & Windows Desktop Polish

อ่าน [RELEASE_050.md](RELEASE_050.md) สำหรับรายการอัปเกรดทั้งหมด (Rich Text โน้ต/ข้อความ, Multi-Tab, Properties, Find Bar, ตราประทับ/เลขไทย, ฟอร์ม Checkbox, DPAPI Key, High-DPI, Open With `.pdf` และ GitHub Release อัตโนมัติ)

# รุ่นก่อนหน้า v0.4.5 — Annotation & Gemini Compatibility Hotfix

อ่าน [RELEASE_045.md](RELEASE_045.md) และ [UX_AUDIT_50_TH.md](UX_AUDIT_50_TH.md) ก่อนทดสอบ.

# รุ่นล่าสุด v0.4.4 — Precision Tools

อ่าน `PROJECT_HANDOFF_TH.md` สำหรับคู่มือครบถ้วน และ `RELEASE_044.md` สำหรับการเปลี่ยนแปลงล่าสุด. ส่วนที่ตามมาคือประวัติรุ่นเก่า.

# อัปเดตล่าสุด 0.3.1

อ่าน [RELEASE_030.md](RELEASE_030.md) ก่อนติดตั้ง รุ่นนี้รวม v0.2.0 และ v0.2.1 แล้ว ไม่ต้องติดตั้งแยก

---

# PDF REO Studio 0.3.1 Beta — Government Edition

รุ่นอัปเกรดจาก 0.1.0 พร้อม Windows hotfix เดิม • Windows 10/11 x64 • Modern Violet • Offline-first

## อัปเดต GitHub เดิม
1. แตก ZIP แล้วเปิดโฟลเดอร์ที่มี app.py, engine.py, studio_upgrade.py, assets, installer, tests (ชุด GitHub Update อยู่ระดับบนสุด; Full Source อยู่ใน PDF_REO_Studio)
2. ไป repository เดิม → Code → Add file → Upload files. ลาก **ไฟล์และโฟลเดอร์ด้านใน** ทั้งหมดไปวางที่ root (ไม่ใช่ ZIP หรือโฟลเดอร์ครอบ) ยอมรับการแทนที่ชื่อเดิม. Workflow `.github/workflows/windows.yml` เดิมใช้ได้ ไม่ต้องสร้างใหม่.
3. Commit changes ด้วยข้อความ `Upgrade PDF REO Studio v0.3.1`. ตรวจว่า app.py, engine.py และ studio_upgrade.py อยู่ระดับเดียวกัน และ installer/build.ps1, installer/PDF_REO_Studio.iss และ assets/app_dark.png เป็นไฟล์รุ่นใหม่.
4. Actions → Build Windows installer → Run workflow → main; ไม่ติ๊ก core_only เพื่อรวม OCR/เสียง. อย่าใช้ Re-run jobs ของ commit เก่า.
5. ถ้าสีเขียว เปิด Summary → Artifacts → ดาวน์โหลด PDF-REO-Studio-Windows. แตก ZIP จะได้ PDF_REO_Studio_0.3.1_Setup_x64_full.exe. ปิดแอปเดิมก่อนติดตั้งทับ ไม่ต้องถอนรุ่นเดิม; ชื่อและ AppId เดิม. ทดสอบไฟล์สำเนาที่ไม่สำคัญก่อน. หากสีแดง ส่ง Log Build and smoke test.

## สิ่งที่ต้องติดตั้งเพิ่ม (AI และ Office เท่านั้น)
- Gemini: เปิด AI Setup, สร้าง key ที่ https://aistudio.google.com/apikey, กรอก key เลือกโมเดลและเปิด AI สำหรับเซสชันนี้. ไม่เก็บ key ลงดิสก์. Free Tier จำกัดโควตา และห้ามส่งข้อมูลลับ/ส่วนบุคคล. ต้องยืนยันทุกครั้งก่อนส่งข้อความไป Google.
- LibreOffice (ทางเลือก): https://www.libreoffice.org/download/download-libreoffice/ ; สำหรับ Word/Excel/PPT → PDF เท่านั้น. ไม่รวมใน Setup. ไม่ต้องติดตั้งถ้าไม่ใช้.
- Full Setup รวม Python, PDF engine, Tesseract tha/eng, PyThaiTTS และฟอนต์ IBM Plex Sans Thai ที่ build ดาวน์โหลดจาก Google Fonts พร้อม OFL. Windows private font registration ยังไม่ได้ทดสอบจริง. fallback: Noto Sans Thai / Leelawadee UI / Segoe UI.

## การใช้งานใหม่
- Merge/Split: เลือกไฟล์ → พรีวิวทีละหน้า → จัดลำดับหรือใส่ช่วงหน้า → บันทึก. ยังไม่ใช่หน้ากริด thumbnail แบบ iLovePDF.
- Editor: เลื่อนหน้าแนวตั้งต่อเนื่อง, เลือกเลขหน้า, Fit, Zoom. ปุ่มหมุน ±90° อยู่ถาวร. จัดหน้ามีพรีวิว หมุนซ้ำ ลบ ย้าย เพิ่มหน้าว่าง แทรก PDF หลังหน้าปัจจุบัน.
- Note/Text/Image: เลือกเครื่องมือ ลากกรอบขนาดเหมาะสม พิมพ์หลายบรรทัดหรือเลือกรูป. กล่องโน้ตแสดงบน PDF; ใช้ Select/Move ลากย้าย หรือคลิกอ่าน. เป็น Stamp Annotation ที่สร้าง appearance เองและไม่ใช่ digital signature. ใช้ Undo/Redo ตามเดิม. แทรกภาพลายเซ็นจากไฟล์หรือคลังที่นำเข้าเอง (จัดเก็บใน LocalAppData ไม่ได้เข้ารหัส).
- Save as PDF: เลือกชื่อใหม่. ตรวจภาพ render ทุกหน้าของสำเนาที่เปิดกลับเทียบเอกสารในหน่วยความจำก่อนเผยแพร่ไฟล์; ถ้าไม่ตรงจะรายงาน error และคงงานแก้ไขไว้. ไม่ใช่การตรวจความสมบูรณ์ของ PDF ทุกมาตรฐาน. สำเนา Editor ไม่เข้ารหัสตามคำเตือนเดิม; ตั้งรหัสใหม่ภายหลังได้.
- Extract text: เปิดหน้าต่างอ่านข้อความก่อน คัดลอกหรือ Export UTF-8 TXT เฉพาะเมื่อสั่ง. OCR: เริ่มหน้าปัจจุบันจากเอกสารที่เปิดอยู่; เลือกทุกหน้าได้. OCR PDF ค้นหาได้เป็นภาพพร้อม text layer; สูญเสียโครงสร้าง ลิงก์ ฟอร์ม และลายเซ็นดิจิทัลเดิม. OCR ยังอ่านผิดได้ ต้องตรวจและแก้ก่อนใช้.
- Smart Reader: OCR หน้าปัจจุบันอัตโนมัติเมื่อเปิด; มี Play/Stop/WAV และ OCR ทุกหน้า. ตรวจข้อความก่อนอ่าน (สูงสุด 12,000 ตัวอักษรต่อครั้ง). ไม่รองรับ Pause/ปรับความเร็ว/sync highlight ในรุ่นนี้.
- AI Office: เลือกข้อความปัจจุบัน/ทั้งเอกสาร/OCR, สรุป ร่างเกษียน ดึงข้อมูล ถามคำถาม หรือแม่แบบไม่ใช้ AI; แก้ร่างก่อนยืนยันและลากลง PDF. จำกัดข้อความต้นฉบับ 24,000 อักขระ; ไม่อนุมัติหรือเซ็นแทนเจ้าหน้าที่. ผลอ้างอิงหน้าอาจผิด ต้องตรวจสอบเอง. AI endpoint ผ่านการทดสอบ mock ไม่ได้เรียก API จริง.
- Register: บันทึกและแก้ไขข้อมูลทะเบียนรับ–ส่งและสถานะใน SQLite ภายในเครื่อง; ส่งออก CSV สำหรับ Excel. ไม่ใช่ระบบสารบรรณออนไลน์หรือส่งต่ออัตโนมัติ. DB ไม่ได้เข้ารหัส. CSV อาจมีข้อมูลส่วนบุคคล ควรเก็บให้ปลอดภัย.
- Compress: ตั้ง MB เป้าหมาย; ลองลดคุณภาพภาพหลายระดับและแจ้งว่าถึงเป้าหมายหรือไม่. Batch: optimize หลาย PDF พร้อมรายงาน. Compare: diff ข้อความ ไม่เทียบภาพ/เลย์เอาต์. Office → PDF ต้องติดตั้ง LibreOffice เพิ่ม.
- Settings: ภาษาเมนูหลัก TH/EN (ยังไม่แปล dialog ทั้งหมด), ธีม, โมเดล AI, ชื่อกลุ่มงาน, เปิด/ปิด continuous scroll.

## สถานะทดสอบและข้อจำกัด
- Linux: pytest 11 tests, GUI smoke test และตรวจ save/render หน้าหมุน 0/90/180/270 ผ่าน; OCR ไทย smoke อ่านได้แต่มีตัวอักษรผิดในตัวอย่าง (เช่น ไ ถูกอ่านเป็นวงเล็บ). ไม่ใช่การยืนยัน OCR แม่น 100%.
- ยังไม่ได้ build Windows 0.3.1, ไม่ได้ยืนยันเสียงไทยจริง, IBM private font Windows, Gemini API จริง, Office conversion บน Windows หรือไฟล์ PDF ต้นฉบับที่ผู้ใช้พบหน้าขาว (ไม่มีต้นฉบับให้ทดสอบ). ต้องตรวจซ้ำบนเครื่องจริง.
- ยังไม่ทำ PDF → Word/Excel, PDF/A, การแก้ข้อความเดิมแบบ reflow, digital signature certificate, autosave/recovery, drag-drop จาก Explorer, thumbnail grid, AI full multi-turn history, การเชื่อมระบบสารบรรณกลาง, สถิติแดชบอร์ด และ localization ทุก dialog.
- อย่าอัปโหลดหนังสือราชการ, API keys, ลายเซ็น, DB หรือไฟล์งานไป GitHub. เก็บสำรองไฟล์ต้นฉบับ. ตรวจ THIRD_PARTY.md และ AGPL obligations ก่อนแจกจ่าย.

## Build เอง (ไม่จำเป็นถ้าใช้ GitHub)
Python 3.12 x64 + Inno Setup 6 เฉพาะเครื่อง Build. รัน BUILD_WINDOWS.bat. Full build ดาวน์โหลด OCR/model/font. RUN_DEV.bat ใช้เปิด core source เพื่อพัฒนา. ทดสอบ `python -m pytest -q tests`, `python app.py --self-test core log.txt`.

## 0.2.1 Visual update
- เพิ่มภาพไอคอน 3D ที่สร้างใหม่ 16 ภาพ และไอคอนเส้นสำหรับแถบเครื่องมือ (ภาพโปร่งใส)
- Dashboard เลื่อนลงได้ การ์ดคลิกได้ทั้งภาพและชื่อ มี hover และรองรับธีมทั้งสอง
- ไม่เปลี่ยนระบบ PDF, OCR, AI หรือ workflow เดิม; ทดสอบบน Windows อีกครั้ง

- ตรวจสอบ assets/icons มีไฟล์ภาพ 19 ไฟล์ (ภาพ 3D 16 ภาพ และแผ่นไอคอนเส้น 3 ธีม) หลังอัปโหลด

## อัปเดต 0.4.0
อ่าน `RELEASE_040.md` สำหรับขั้นตอนและข้อจำกัดล่าสุด ข้อมูลในส่วนก่อนหน้าเป็นประวัติรุ่นเดิม ให้ยึดเอกสาร 0.4.0 เป็นหลักเมื่อข้อมูลขัดกัน.

## อัปเดต 0.4.1
อ่าน `RELEASE_041.md` สำหรับวิธีเลือก/ย้ายและแก้ไขขนาดโน้ต การอัปเดตนี้ไม่เปลี่ยนระบบ OCR เสียง พิมพ์ หรือ Gemini

## อัปเดต 0.4.2
แก้เสียงยาวเกิน 510 phonemes โดยสร้างและเล่นทีละช่วง พร้อมปรับหน้าพิมพ์และ Ctrl+P ดู RELEASE_042.md


## v0.4.3 — Gemini Clipboard Hotfix
กดวาง API Key ใน AI Setup หรือ Ctrl+V / Shift+Insert; ตรวจจำนวนตัวอักษรโดยไม่ต้องเปิดเผย Key. ดู RELEASE_043.md
