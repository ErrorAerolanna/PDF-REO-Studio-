# PDF REO Studio 0.4.0 — Professional Government Edition (Beta)

## การอัปเดต
แตก ZIP และอัปโหลดไฟล์/โฟลเดอร์ภายในขึ้น Repository เดิม (ไม่อัปโหลด ZIP ทั้งก้อน) ตรวจสอบ pro_engine.py, pro_ui.py, assets/windows_print.ps1, assets/windows_voice.ps1, installer/build.ps1, requirements.txt, RELEASE_040.md แล้ว Commit. ใช้ Actions > Build Windows installer > Run workflow (ไม่เลือก Core-only). ดาวน์โหลด Artifact เมื่อ Success. ปิดโปรแกรมเดิมก่อนติดตั้งทับ. ตัวติดตั้งยังไม่ลงนามดิจิทัล; ตรวจสอบแหล่งที่มาก่อนเปิด.

## Smart OCR & Reader
- OCR หน้าที่เปิดอยู่ / ทุกหน้า / ช่วงหน้า (Current / All / 1-3,5), 150–600 DPI, หมุนด้วยตนเอง 0/90/180/270, เพิ่มคอนทราสต์และความคมชัด, ภาษาไทย/อังกฤษ
- Offline quality ทดลองสองรูปแบบการจัดหน้าและแสดงผลทางเลือก; confidence จาก Tesseract ไม่ใช่อัตราความถูกต้องจริง
- Gemini Vision ส่งภาพโดยตรง; Hybrid แสดงผล Gemini และผล Tesseract ทางเลือก ไม่ได้ผสานข้อความโดยอัตโนมัติ; ต้องยืนยันส่งข้อมูลทุกครั้งและเปิด Cloud AI ก่อน ใช้ key เดิม (กรอกใหม่แต่ละ session) ไม่ส่ง key ไปที่ GitHub
- ห้ามส่งเอกสารลับ ข้อมูลส่วนบุคคล หรือข้อมูลที่องค์กรไม่อนุญาตไป Cloud; Free Tier อาจใช้ข้อมูลพัฒนาบริการ มีโควตา/เงื่อนไขจาก Google; ไม่มีการรับประกัน OCR ครบถ้วนหรือแม่นเท่า Google Docs
- แสดงต้นฉบับกับข้อความแก้ไขได้ คัดลอก TXT/Word; Searchable PDF ใช้ Tesseract เดิมจากภาพ ไม่ใช่ผลแก้ไขหรือ Gemini; แจ้งเตือนก่อนสร้างสำเนาแบบ raster
- Reader ทำ OCR หน้าปัจจุบันอัตโนมัติ ใช้ผล OCR ที่ตรวจแก้แล้ว (ไม่ OCR ซ้ำเมื่อกดเล่น) มี Play/Resume, Pause, Stop, test Thai voice, WAV, volume, elapsed/duration. ใช้ pygame เล่นไฟล์ WAV, PyThaiTTS แบบ bundled หรือ Thai SAPI ที่ติดตั้งบน Windows; ไม่เลือกภาษาอังกฤษแทนโดยเงียบ ๆ. ความเร็ว bundled เป็นการปรับ sampling rate จึงเปลี่ยน pitch; Windows Thai ใช้ rate ของ SAPI. ยังไม่รองรับ MP3, seek และไฮไลต์ประโยคตามเสียง

## Print Studio
Ctrl+P / Dashboard / Ribbon File. เลือกเครื่องพิมพ์จาก Windows, หน้า, ชุด, ขนาด A4/A3/A5/Letter/Legal, แนว, 1/2/4/6/9/16 ต่อแผ่น, Fit/Actual/Shrink, ขอบ, คี่/คู่, ย้อนลำดับ, สี/ขาวดำ, annotations, duplex (ถ้า driver รองรับ). พรีวิวจัดหน้าจริง, export PDF จาก layout (raster 300 DPI), ส่งพิมพ์ผ่าน Windows System.Drawing.Printing. Actual อาจถูกตัดขอบ; เครื่องพิมพ์มีขอบทางกายภาพและ driver อาจปรับสี/ขนาด. Microsoft Print to PDF ให้ใช้ปุ่มบันทึก PDF ตามพรีวิว; ไม่อ้างว่ารองรับ booklet/หน้าต่าง driver properties ในรุ่นนี้.

## More tools
สร้าง PDF เปล่า, crop เท่ากันสี่ด้าน (ไม่ใช่ redaction), replace page, extract embedded images (ไม่ใช่ภาพสแกนทุกหน้า), bake annotations and widgets, scan cleaner สร้างสำเนาภาพขาวดำ, bookmarks ขั้นพื้นฐาน, AcroForm text fields (ไม่รองรับ XFA และฟอนต์ไทยของฟอร์มทุกชนิด). Diagnostics รายงานสถานะการติดตั้ง ไม่ใช่การรับรองทุกระบบทำงาน; ไม่มี API key หรือข้อความเอกสารในรายงาน.

## ขอบเขตและการทดสอบ
ทดสอบ source ใน Linux/Xvfb; Windows build, printer driver, SAPI, PyThaiTTS และ pygame กับอุปกรณ์เสียงจริง, Gemini API จริงยังไม่ยืนยัน. GUI smoke ใช้เครื่องเล่นเสียงจำลองและไฟล์ WAV ตัวอย่าง; ไม่ทดสอบอุปกรณ์เสียงจริง. ไม่มีไฟล์ตัวอย่างหนังสือราชการของผู้ใช้ จึงยังไม่ได้ benchmark OCR เทียบ Google Docs. PaddleOCR, Cloud Vision API, auto deskew, auto orientation, OCR บริเวณที่ลาก, OCR ตาราง, cache ผล OCR, multi-tab, split view, WIA scan, PDF/A, certificate signature, booklet, driver properties, MP3, full translation และฟังก์ชันขั้นสูงอื่นไม่ได้รวมในรุ่นนี้. ไม่มี Ollama. 
