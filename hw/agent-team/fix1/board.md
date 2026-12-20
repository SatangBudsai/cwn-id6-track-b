# board.md · run cwn6b-fix1
กระดานความรู้กลาง: อ่านก่อนเริ่มงาน เพิ่มข้อค้นพบแบบต่อท้ายเท่านั้น (ระบุผู้เขียนและเวลา)

- [2026-12-21 00:24:05 · FIX1@yolo1] GIT_DIR_HOST ค่าเริ่มต้นต้องเป็น ../../.git เพราะแอปอยู่ที่ <repo>/hw/app (แก้แล้วใน docker-compose.yml และ .env.example) ถ้าใช้ ../.git Docker จะสร้าง hw/.git ว่างขึ้นมา และ build-stamp จะแสดง unknown

- [2026-12-21 00:24:05 · FIX1@yolo1] web ใช้ next 15.5.31 และ overrides postcss 8.5.35 แล้ว npm audit = 0 vulnerabilities (build ผ่าน · unit 88/88)

- [2026-12-21 00:24:05 · FIX1@yolo1] ทดสอบในโครง repo จริง (clone/hw/app, project cwn6b-fix) ผ่าน: health 200 · build-stamp commit ตรงกับ HEAD · dispatcher.test 11/11 · smoke 17/17 · V16 ตามสเปก (stop mock-ai-1, รอ 10 วินาที, ส่ง 20) OK 20/20
