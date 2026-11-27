# PDF REO Studio — Government Edition 0.1.0 Beta

โปรแกรม Desktop สำหรับ Windows 10/11 x64 • UI ภาษาไทย/อังกฤษบางส่วน • Modern Violet Dark/Light • Offline-first

**สถานะ:** ซอร์สโค้ดทำงานจริง มีการทดสอบ Python/PDF engine และ GUI บน Linux/Xvfb แล้ว ไม่ใช่ไฟล์ติดตั้ง Windows ที่ทดสอบสำเร็จแล้ว ตัวติดตั้ง Windows จะถูกสร้างเมื่อสั่ง build และผ่าน frozen smoke test บน Windows เท่านั้น Full edition (โมเดลเสียงและ OCR ที่ bundle) ยังไม่ได้ทดสอบจริงบน Windows

## วิธีที่ 1 — สร้าง Setup.exe โดยไม่ต้องลงเครื่องมือพัฒนาบนคอมของคุณ (GitHub Actions)
1. แตก ZIP ให้ได้โฟลเดอร์โปรเจกต์ที่มี app.py และ .github/workflows/windows.yml
2. สร้าง repository ของคุณเองใน GitHub (แนะนำ private ระหว่างทดสอบ) แล้วอัปโหลดไฟล์และโฟลเดอร์ทั้งหมด **รวม .github**; ใช้ git push จะง่ายกว่าอัปโหลดทางเว็บ
3. ไปแท็บ Actions → Build Windows installer → Run workflow → เลือก core_only = false สำหรับ Full; true สำหรับทดสอบรุ่นหลักก่อน
4. เมื่อ workflow สำเร็จ (สีเขียว) เปิด run นั้น แล้วดาวน์โหลด Artifact: PDF-REO-Studio-Windows แตก ZIP จะพบ PDF_REO_Studio_Setup_x64_full.exe หรือ _core.exe
5. เปิด Setup.exe บน Windows และทดลองเอกสารที่ไม่สำคัญก่อน โปรแกรมยังไม่มีลายเซ็นดิจิทัล Windows อาจขึ้นคำเตือน SmartScreen ให้ตรวจสอบว่าเป็นไฟล์จาก workflow ของคุณเองก่อนใช้งาน

ไม่มีการอัปโหลดไฟล์ PDF ในการ Build นี้ อย่าอัปโหลดเอกสารงานราชการเข้า repository

## วิธีที่ 2 — Build บน Windows เอง
- ใช้ Python 3.12 x64 (https://www.python.org/downloads/windows/) และ Inno Setup 6 รุ่นล่าสุด (https://jrsoftware.org/isdl.php) **เฉพาะเครื่องที่ใช้สร้าง Setup**
- แตก ZIP ไปยังโฟลเดอร์ที่มีสิทธิ์เขียน เช่น C:\REOStudio
- ดับเบิลคลิก BUILD_WINDOWS.bat (Full; อาจต้องสิทธิ์ administrator เพื่อให้ Tesseract installer ทำงานครั้งแรก) ต้องมีอินเทอร์เน็ตขณะ Build
- หากต้องการ Core: เปิด PowerShell แล้วใช้ `powershell -ExecutionPolicy Bypass -File installer\build.ps1 -CoreOnly`
- เมื่อ Build และ self-test สำเร็จ ตัวติดตั้งอยู่ใน installer\output\
- หาก Full Build ไม่ผ่าน ให้ดูข้อความ error; อย่าถือว่า Core มี OCR/เสียงที่ bundle แล้ว
- Tesseract Windows 5.5.0 ดาวน์โหลดจาก GitHub release ที่ระบุ checksum ไว้ หากเครื่องมี Tesseract ใน Program Files อยู่แล้วจะใช้ชุดนั้นแทน โมเดล OCR tha/eng ดาวน์โหลดจาก tessdata_best; ยังไม่ได้ pin commit โมเดล ตรวจสอบแหล่งก่อนแจกจ่าย
- PyInstaller รวม Python, Tk, PyMuPDF, Pillow และสำหรับ Full รวม Tesseract พร้อมภาษาไทย/อังกฤษ + PyThaiTTS และ dependencies. ผู้ใช้ปลายทางไม่ควรต้องติดตั้ง Python/OCR แยกเมื่อ Full build ผ่านและตรวจสอบบนเครื่องสะอาดแล้ว

## ทดลองซอร์สแบบเร็ว
ติดตั้ง Python 3.12 x64 จากนั้นดับเบิลคลิก RUN_DEV.bat (Core) ใช้อินเทอร์เน็ตครั้งแรกเพื่อติดตั้ง dependencies; OCR ต้องมี tesseract ใน PATH หรือ vendor/tesseract; เสียงต้องติดตั้ง requirements-full.txt เพิ่มใน venv

## วิธีใช้ Editor
เปิด PDF → เลือกเครื่องมือ → เลือกสีจาก 16 สีหรือกำหนดเอง → ลากกรอบครอบข้อความหรือวาดปากกา → บันทึกสำเนาเป็นชื่อใหม่
- โน้ต: เลือกโน้ต แล้วคลิกตำแหน่งบนหน้า พิมพ์ข้อความ ดับเบิลคลิกในรายการ Annotations เพื่ออ่าน
- ลบ Annotation: คลิกบน annotation หรือเลือกจากรายการด้านขวาแล้วลบ ไม่ใช่การลบข้อความเดิม
- Ctrl+Z / Ctrl+Y: ย้อนกลับและทำซ้ำ (เก็บ snapshot สูงสุด 12 รายการ/ประมาณ 100 MB ยกเว้น snapshot เดียวที่มีขนาดใหญ่)
- Ctrl+O เปิดไฟล์, Ctrl+S บันทึกสำเนา (ไม่ทับต้นฉบับ)
- ตราประทับ ลายน้ำข้อความ และลายเซ็นภาพใช้ตำแหน่งคงที่ใน Beta; ไม่ใช่ Digital Signature ตามใบรับรอง
- ปกปิดข้อมูล (Redact) ลบเนื้อหาบริเวณที่เลือกจริง แต่ต้องตรวจสอบผลและ metadata/ไฟล์แนบอื่นก่อนเผยแพร่ ไม่ใช่ระบบ sanitize เอกสารทั้งหมด
- PDF ที่เข้ารหัส: โปรแกรมแจ้งเตือนก่อนเปิดแก้ไข; สำเนาจะไม่เข้ารหัส ให้ตั้งรหัสใหม่ในเมนูความปลอดภัย
- OCR สร้างเอกสารใหม่จากภาพ 300 DPI และ text layer; ลิงก์ ฟอร์ม โครงสร้างและลายเซ็นดิจิทัลเดิมอาจหาย หลีกเลี่ยง OCR เอกสารที่ต้องรักษาโครงสร้างเดิม
- Thai Reader: ดึงข้อความหน้าปัจจุบันหรือทั้งหมด ปรับแก้ได้ก่อนอ่านและส่งออก WAV, จำกัด 12,000 อักขระต่อครั้ง; Full ใช้โมเดล offline MakHam Paradee หนึ่งเสียง ไม่ใช่เสียงที่ได้รับการยืนยันคุณภาพภาษาไทยจริงบน Windows แล้ว

## ขอบเขตที่ยังไม่ได้ทำใน Beta
แปลง Word/Excel/PPT, แก้ไขตัวอักษรเดิมแบบจัดหน้าใหม่, PDF/A, batch processing เต็มรูปแบบ, drag-and-drop, thumbnail, บีบอัดแบบตั้งเป้า MB, ระบบลายเซ็นดิจิทัล, autosave, คลังลายเซ็น, English UI เต็มรูปแบบ, voice speed/pause/highlight-sync และการทดสอบขนาดใหญ่หรือ accessibility เต็มรูปแบบ. Optimize ปัจจุบันใช้การเก็บวัตถุและ deflate ไม่ลดความละเอียดภาพ ไม่รับประกันว่าขนาดลดลง

## ความเป็นส่วนตัวและการแจกจ่าย
ไม่ส่ง PDF ไปยัง cloud จากโค้ดแอป มีไฟล์ชั่วคราวระหว่าง OCR/อ่านเสียง และบันทึกธีมไว้ใน LocalAppData; ไฟล์เสียงชั่วคราวลบเมื่อหยุดหรือปิดโปรแกรมตามปกติ อย่าใช้กับเอกสารลับจริงก่อนทดสอบและตรวจนโยบายองค์กร. โปรดอ่าน THIRD_PARTY.md; PyMuPDF ใช้ AGPLv3 หรือ commercial license; โปรเจกต์นี้ให้เป็นต้นแบบภายใต้ AGPLv3 สำหรับการแจกจ่าย ต้องปฏิบัติตามข้อกำหนดทั้งชุด dependencies และจัด corresponding source/notice ตามเงื่อนไขจริงก่อนแจกจ่าย
