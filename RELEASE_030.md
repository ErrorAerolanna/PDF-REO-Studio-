# Hotfix 0.3.1 — Gemini & Desktop icon
- Gemini API replaces the local LLM integration. AI is OFF at launch; key stays in session memory, model ID only persists. Settings > Gemini AI Setup. Create key at https://aistudio.google.com/apikey. Test with generic text, then enable and apply. Free tier is limited; avoid billing if you want free only. Check Google terms, agency permissions and redact sensitive content before sending. No external requests without explicit consent. No API key in GitHub.
- Dark purple rounded icon with light interior, transparent outer corners. Installer references a new version-specific ICO path for Desktop and Start Menu; select desktop shortcut during upgrade. If an old manually customized shortcut remains, delete only that shortcut and recreate it using installer.
- Tests: 18 pytest cases passed on Linux; core self-test, existing GUI smoke, Gemini setup/consent mock GUI checks passed. No live Gemini request or Windows v0.3.1 build performed.
- Other known limitations of 0.3.0 still apply; below is the prior feature inventory with AI details updated.

# PDF REO Studio 0.3.1 — Unified Government Beta

## ใช้แพ็กเกจนี้ครั้งเดียว
แตก ZIP แล้วอัปโหลดไฟล์ทั้งหมดที่ระดับ root ของ GitHub repository เดิม (ไม่อัปโหลด ZIP และไม่อัปโหลดโฟลเดอร์ครอบอีกชั้น) โดยตรวจสอบว่ามี `polish.py`, `exports.py`, `app.py`, `studio_upgrade.py`, `engine.py`, `requirements.txt`, `requirements-full.txt`, `assets/`, `installer/` และ `tests/` อยู่ในระดับเดียวกันตามลำดับไฟล์ในแพ็กเกจ หาก repository เดิมมี `.github/workflows/windows.yml` อยู่แล้วใช้เดิมได้ จาก Actions เลือก Build Windows installer → Run workflow, branch main, ไม่ติ๊ก core_only. หลัง Build สำเร็จ ดาวน์โหลด Artifact, แตก ZIP, ปิดโปรแกรมรุ่นเก่าและติดตั้ง Setup x64 full เพียงครั้งเดียว. ไม่จำเป็นต้องติดตั้ง v0.2.0/0.2.1 ก่อน.

## การใช้งานเพิ่ม
- Ribbon: แท็บไฟล์ / คำอธิบาย / จัดการหน้า / อ่านและ AI; ปุ่มนำทางและเครื่องมือหลักอยู่ด้านล่างเสมอ.
- เลือก/ย้าย: ลากกรอบครอบข้อความที่ไม่ใช่ annotation เพื่อเปิดแถบลอย ไฮไลต์ ขีดใต้ คัดลอกข้อความที่อยู่ในกรอบ. หากลากจาก annotation แบบ REO จะเป็นการย้าย annotation.
- Visual page manager: คลิกเลือกหน้า, Ctrl+คลิกเลือกหลายหน้า, ลาก thumbnail เพื่อย้ายหนึ่งหน้าภายในชุด 20 หน้า, ใช้ลูกศรขึ้น/ลงเพื่อย้ายข้ามชุด, หมุน/ลบหลายหน้าได้, แทรกหน้าว่างหรือ PDF. บันทึกสำเนาเมื่อทำเสร็จ.
- Merge: ลากการ์ดไฟล์เพื่อเรียงในชุด 16 ไฟล์ หรือใช้ลูกศรข้ามชุด; ดูพรีวิวทั้งไฟล์ด้วยปุ่ม Preview. Split: คลิก thumbnail เพื่อเลือกแยกเป็นไฟล์ทีละหน้า หรือพิมพ์ช่วง เช่น 1-3,5-7 เพื่อรวมช่วงเป็นหนึ่งไฟล์ต่อช่วง. เว้นว่างแยกทุกหน้า.
- ดาวบนการ์ดปักหมุด: แสดงรายการโปรด 4 รายการแรกบน Dashboard; กดดาวซ้ำเพื่อเอาออก.
- Splash / loading: หน้าจอเปิดตัวโลโก้, progress bar แบบไม่ระบุเปอร์เซ็นต์และเวลาที่ผ่านไป; มาสคอต REO Assistant ใช้ภาพ AI robot เดิมที่สร้างเฉพาะแอป.
- Settings → Workspace / Recovery / AI: เปิดการเก็บสำเนากู้คืนทุก 30 วินาที (ค่าเริ่มต้นปิด; เป็น PDF ไม่เข้ารหัส เก็บสำเนาเดียวในโปรไฟล์ผู้ใช้ ไม่ควรเปิดกับหนังสือลับ). ปุ่มเปิดสำเนากู้คืน, เมื่อบันทึกสำเร็จจะลบสำเนา.
- PDF → Word: ส่งออกข้อความเป็น DOCX ที่แก้ไขได้ ไม่เลียนแบบ layout. PDF → Excel: ส่งออกเฉพาะตารางที่ตรวจพบเป็น XLSX; ค่าที่ขึ้นต้นด้วย = เก็บเป็นข้อความ ไม่รันเป็นสูตร. สแกนควรทำ Searchable PDF ก่อน. ตรวจสอบผลทุกครั้ง.
- AI Setup: Gemini API แบบเลือกเปิดใช้งานต่อเซสชัน ใช้ key ของผู้ใช้ ไม่บันทึก key ลงไฟล์ ส่งข้อมูลเมื่อยืนยันเท่านั้น. ไม่ส่งข้อมูลลับ/ส่วนบุคคล. ตรวจคำตอบและเลขหน้า.
- Office add-on: ติดตั้ง LibreOffice ผ่าน WinGet หรือเว็บทางการ เมื่อต้องใช้ Office → PDF เท่านั้น. Windows บางเครื่องไม่มี WinGet หรือไม่อนุญาตติดตั้งโปรแกรมเสริม ให้ติดต่อผู้ดูแลระบบ. LibreOffice ไม่รวมไบนารีใน Setup หลัก.
- Presentation mode: เปิดเอกสารเต็มจอ ลูกศรซ้ายขวาเปลี่ยนหน้า Esc ปิด.

## การทดสอบ/ข้อจำกัด
15 automated tests ผ่านบน Linux (รวมการส่งออก Word/Excel และ OCR ตัวอย่าง), core self-test ผ่าน, GUI smoke test ผ่าน (ลาก thumbnail, floating highlight, ribbon, favorites, recovery). Windows build v0.3.1, actual Thai TTS, Gemini live API, WinGet และฟอนต์ที่ติดตั้งจริงยังต้องตรวจบน Windows. โปรแกรมยังเป็น Beta. PDF/A validator/conversion, การลงนามด้วยใบรับรองดิจิทัล, การรักษา layout ของ PDF→Office แบบเต็ม, การแปลอังกฤษทุกข้อความและสารบรรณหลายผู้ใช้ยังไม่รวม. Dialog ของระบบปฏิบัติการ (เลือกไฟล์/ยืนยัน) บางส่วนยังเป็น native. ไม่รับประกันว่า OCR หรือ AI ถูกต้องทั้งหมด. เอกสารจริงควรทดสอบด้วยสำเนาและตรวจผลด้วย PDF viewer อื่นก่อนนำไปใช้งาน.
