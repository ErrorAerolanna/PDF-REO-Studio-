# v0.4.5 — Annotation & Gemini Compatibility Hotfix (Beta)

- รายการคำอธิบายผูกกับเอกสารและหน้า; ตรวจ xref ก่อนลบ ไม่ใช้รายการเก่าลบวัตถุอื่น
- ลบบนสำเนาในหน่วยความจำที่เปิดใหม่เพื่อลดปัญหา page cache; ตรวจผลก่อนแทนเอกสารที่กำลังแก้; ล้าง selection และอัปเดตรายการ; Undo/Redo และ rollback คงอยู่
- เพิ่ม /NM ที่ไม่ซ้ำให้ REO overlay ใหม่; ไฟล์เก่าที่ไม่มี /NM ยังใช้ xref ได้
- Gemini AI Setup: ปุ่มโหลดรายชื่อโมเดล GET /v1beta/models พร้อม pagination; filter generateContent และตัดชื่อโมเดลเฉพาะทาง; พิมพ์ ID เองได้; ไม่เลือก/เปลี่ยนโมเดลโดยอัตโนมัติ; ไม่รับประกัน Free Tier หรือ multimodal ของทุก ID
- API key ไม่จำกัด prefix และส่งทาง header ไม่ลงไฟล์; ถ้าใส่ key แต่ไม่เปิด Cloud AI จะถามก่อน; ปิด Cloud ตามค่าเริ่มต้น; ทดสอบข้อความโดยไม่ส่งเอกสาร
- ไม่เปลี่ยน OCR/voice/printing; ไม่มี Ollama
- UX_AUDIT_50_TH.md เป็นการจำลองบทบาท 50 คนและแผน UAT ไม่ใช่ผลสำรวจจริง

ผลทดสอบ Linux: 54 automated tests passed; GUI deletion/undo/redo/save, clipboard, Gemini consent และ core self-test ผ่าน. ยังไม่ทดสอบ PDF ต้นฉบับที่พบ error, API จริง, Windows full build หรือ printer/voice บน Windows. การลบบน snapshot เพิ่ม RAM ชั่วคราวในเอกสารใหญ่ จึงต้องทดสอบ performance เพิ่ม. ยังไม่ใช่ v1.0.
