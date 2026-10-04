# CPD Project — Context & Working Notes

> ไฟล์นี้เป็น "หน่วยความจำ" ของโปรเจกต์ สรุปเป้าหมาย งานที่มี และการตัดสินใจสำคัญ
> เพื่อให้ทุก session (และทีม) หยิบงานต่อได้โดยไม่ต้องเริ่มใหม่
> อัปเดตล่าสุด: 2026-10-04 (ปรับให้ตรงกับคำตัดสินใน `docs/analysis/04`–`09`)

---

## 1. เป้าหมายของโปรเจกต์ (Goal)

เป้าหมายสามข้อ ตามลำดับ (ผู้ใช้ยืนยัน 2026-10-04; `docs/analysis/04-goal-and-problem-definition.md` ข้อ 1):

1. สร้าง **1-D k-means ตามเปเปอร์ Ckmeans.1d.dp** (Wang & Song, 2011) โดยเปลี่ยน objective
   function จาก withinss เป็น **Ω′ (Omega prime)** ของเปเปอร์ CPD (PeerJ CS 2804) — หา
   partition ของคะแนน (1-D) ที่ทำให้ **Ω′ สูงสุด**
2. ทดลองกับหลาย dataset เพื่อตีพิมพ์ — บทความมาก่อน
3. ออกแบบระบบและ UI ให้ใช้งานได้จริง สำหรับนักวิจัยและผู้ตัดเกรด — ทำทีหลัง

ลำดับงาน: ตัวหลัก → ทดลอง → UI

> **คำตัดสินและหลักฐานทั้งหมดอยู่ใน `docs/analysis/04`–`09`** (เป้าหมายและนิยามปัญหา `04`,
> ชั้นใน `05`, ชั้นนอก `06`, กติกาเสมอ / ข้อมูลน้อยเกินไป / ตัวอักษรเกรด `07`, ผลตรวจ `08`,
> แผนสร้างตัวหลัก `09`) ถ้าไฟล์นี้ขัดกับ `docs/analysis` ให้ถือ `docs/analysis` เป็นหลัก

---

## 2. แหล่งข้อมูลในโปรเจกต์ (Sources)

### 2.1 `Ckmeans.1d.dp_...pdf` — Wang & Song (2011), R Journal
DP ที่รับประกัน optimal 1-D k-means (objective = withinss)
- Recurrence: `D[i,m] = min over j { D[j-1,m-1] + d(x_j..x_i) }`, runtime O(n²k)
- **withinss decompose ได้** เป็นผลรวมของแต่ละ cluster → DP ใช้ได้ตรง

### 2.2 `peerjcs2804 1.pdf` — Banditwattanawong & Masdisornchote (2025), PeerJ CS
เสนอ metric **Ω′** (DOI 10.7717/peerj-cs.2804), Eq. (2): Ω′ = Ω1·Ω2·Ω3
- เสนอ 4 วิธี: WGF-CPD (heuristic widest-gap), K-CPD (k-means วนแล้วเลือก Ω′ สูงสุด),
  PAM-CPD, M-CPD (รวมทั้งหมดเลือกดีสุด)
- Algorithm 1–4: เริ่มจาก |L| เกรด แล้ว "ลด" จำนวนเกรดตาม Requirement 1 (while j ≤ Θ)

### 2.3 `run_cpd_theta_version.py` — โค้ดเดิมของผู้ใช้
- `calculate_omega()` เวอร์ชันย่อ **ไม่ตรง Ω′ เต็มสมการ** (ใช้ np.std = population,
  ไม่แยก Ω1·Ω2·Ω3) → ถูกแทนที่ด้วย `calculate_omega_prime()` ใหม่ (ดูข้อ 6)

### 2.4 `data/wgp_manual.csv` — ข้อมูลจริง
คะแนนจริง 139 คะแนน พร้อมผลตัดเกรดมือสองรอบ เป็นคะแนนชุดเดียวกับ `file/input/221.xlsx`
(139 ค่าเท่ากันทุกค่า) จึงมีข้อมูลจริงของโครงการชุดเดียว (`docs/analysis/05` ข้อ 5)

---

## 3. ผลลัพธ์ Implementation (ไฟล์ใหม่ในโปรเจกต์)

### `omega_ckmeans/` — แพ็กเกจของวิธีใหม่ (ตัวหลักของโครงการ)
ใช้ numpy และไลบรารีมาตรฐานเท่านั้น คำนวณบนตารางจำนวนเต็ม ข้อกำหนดอยู่ใน `docs/analysis/05`–`07`
แผนและเกณฑ์ผ่านอยู่ใน `docs/analysis/09` เทสต์อยู่ใน `tests/` (`python -m pytest`)
- `evaluate_partition(scores, cuts, num_labels, U, L)` — Ω′ ของการแบ่งใดก็ได้ ใช้ประเมินวิธีอื่นได้
- `optimal_partition(scores, k, num_labels, U, L)` — การแบ่ง k กลุ่มที่ Ω′ สูงสุดจริง (ชั้นใน)
- `grade(scores, labels, U, L)` — กติกาครบชุด: เลือกจำนวนเกรดด้วย θ ≤ Θ, กติกาเมื่อเสมอ,
  กรณีตัดเกรดไม่ได้, และตัวอักษรเกรด
- `scripts/check_against_prototype.py` — เทียบแพ็กเกจกับต้นแบบใน `docs/analysis/proto/` และวัดเวลา

### `optimal_cpd_omega_prime.py` — โค้ดเดิม ที่ `server.py` ยังใช้
ไม่ใช่วิธีใหม่ `calculate_omega_prime` มีข้อบกพร่องจากเลขทศนิยมสองจุดที่รู้แล้วและยังไม่ได้แก้
(`docs/analysis/09` ข้อ 2) จะเปลี่ยนให้เรียกแพ็กเกจใหม่พร้อมงานระบบ
- `calculate_omega_prime(values_desc, cuts, num_labels, U, L, ddof=1)` — Ω′ ตาม Eq.(2)
- `exhaustive_optimal(...)` — brute-force C(n-1,k-1) รับประกัน optimal จริง (fixed-k หรือ sweep k)
- `ckmeans_1d_dp(...)` + `dp_best(...)` — DP O(n²k) หา SSE-optimal ต่อ k แล้วเลือก k ที่ Ω′ สูงสุด

### `run_cpd_omega_prime.py` — verify + benchmark
- รับ path CSV/xlsx ได้ (`python3 run_cpd_omega_prime.py scores.csv`); ไม่ใส่ = ใช้ demo Table 3
- ผ่าน 2 verification: (1) Table 3 → A1=0.0824≈0.08, A2=0.2205≈0.22, และ Ω1/Ω2/σ ตรง;
  (2) exhaustive ≥ DP ทุก k

---

## 6. FINDINGS สำคัญจาก implementation (อ่านก่อนทำต่อ)

1. **Ω1 = 1 − |Θ−θ|/Θ** ⚠️ **แก้แล้ว (2026-08-01)** — เดิมโค้ดใช้ `θ/Θ` ซึ่ง**ผิด**
   - ดึงข้อความจริงจาก paper หน้า 8 ได้ worked examples ตรงๆ:
     `A1: (1 − |2−1|/2) × (10−0)/(10−0) × 1/(1+5.07) = 0.08`
     `A2: (1 − |2−2|/2) × (6−0)/(7−0) × 1/(1+2.89) = 0.22`
   - **ทำไมไม่มีใครจับได้**: บน Table 3 ทั้ง A1 (θ=1,Θ=2) และ A2 (θ=2,Θ=2) มี θ ≤ Θ
     ซึ่งเป็นช่วงที่สองสูตรให้ค่า**เท่ากันเป๊ะ** → `test_paper_examples()` ผ่านทั้งที่สูตรผิด
   - **พังตอน θ > Θ**: สูตรถูกต้องต้องลดลง แต่ `θ/Θ` ไป clamp ติดเพดาน 1.0
     เช่น θ=3,Θ=2 → ถูก 0.5 / ผิด 1.0 ; θ=6,Θ=1 → ถูก 0.0 / ผิด 1.0
   - semantic: Θ = จำนวนเกรดที่ **"ought to remain unassigned"** (paper บรรทัด 399-400)
     ดังนั้นเป็น penalty **สองทาง** — เว้นน้อยไปหรือมากไปก็โดนหักทั้งคู่
   - θ = |L| − N (จำนวนเกรดที่ไม่ถูก assign), Θ = จำนวน gap ใน {γu, δi, γl} ที่ ≥ PVI ที่กว้างสุด
   - Ω1 = 1 ถ้า Θ = 0 ; clamp ให้อยู่ [0,1]

2. **σ ใน Ω3 ใช้ sample std (ddof=1)** ไม่ใช่ population — ตรวจแล้วให้ σ=5.07 (A1), 2.89 (A2)
   ตรงเปเปอร์ (โค้ดเดิม `run_cpd_theta_version.py` ใช้ np.std ddof=0 = ผิด)

3. **D_min/D_max ใน Ω2 นับเฉพาะ gap ระหว่างค่าที่อยู่ติดกัน** (ไม่รวม γu, γl); δi เป็น subset
   ของ gap เหล่านี้ → Ω2 ∈ [0,1] เสมอ

4b. **WGF-CPD reduce-from-|L| (Algorithm 1) — implement แล้ว** `wgf_reduce()` ใน
   `optimal_cpd_omega_prime.py` เริ่มจาก |L| เกรด แล้วตัดทีละตัวขณะที่ Θ ≥ 1
   - **กฎการตัด label**: ตัด label ที่อยู่**ใต้ gap ที่เข้าเงื่อนไข** ถ้า gap นั้นคือ γl
     (อยู่ใต้ label ต่ำสุด) → ตัด label ต่ำสุดทิ้ง แล้วคะแนนที่กำพร้ายุบขึ้นไปรวมกับ label ที่เหลือ
   - verify กับ `CPDtemplateV2.xlsx` (ทำมือ 139 คะแนน, |L|=8): iter1 N=8 θ=0 Θ=1 Ω1=0
     → ตัด F → iter2 N=7 θ=1 Θ=1 Ω1=1.0, D กลายเป็น [39.5..35] PVI=4.5 **ตรงเป๊ะ**
   - ⚠️ **บั๊กที่รู้ ยังไม่ได้แก้** (`docs/analysis/01-verification-2026-09-27.md`): เงื่อนไขหยุดของ
     `wgf_reduce` ในข้อถัดไป**ไม่ตรงเปเปอร์** Algorithm 1 ใช้ `while j ≤ Θ` และคืน `argmax Ω′`
     ตามเปเปอร์ข้อมูลจริงได้ N = 7, Ω′ = 0.1168 (เท่ากับที่ตัดมือ) ไม่ใช่ N = 3
   - **เงื่อนไขหยุด: วนจน Θ = 0** (Requirement 1 เป็น *constraint* ไม่ใช่คะแนนที่จะ maximize)
     ผลลัพธ์ที่คืนคือ state สุดท้ายที่ Θ=0 **ไม่ใช่** iteration ที่ Ω′ สูงสุด
     บนข้อมูลจริงนี้: N=8→7→6→5→4→**3** (Θ=0, Ω′=0.0383) ทั้งที่ N=7 มี Ω′=0.1168 สูงกว่า
   - หมายเหตุ: ค่า 0.125 ในชีตเป็น *unconditional* metric คนละตัวกับ Ω′ Eq.(2) — อย่าเอามาเทียบ

4. **⚠️ Ω′ DEGENERACY — finding ที่สำคัญที่สุด**: การหา argmax Ω′ อิสระข้าม k ทุกค่า
   **ยุบไปที่ N=1 (เกรดเดียวทั้งชั้น) แล้วได้ Ω′=1.0 แบบ trivial** — 9 จาก 11 ชุดทดสอบ
   (`docs/analysis/04` ข้อ 4) ข้อความฉบับก่อนของไฟล์นี้เขียนว่ายุบที่ N=2 ซึ่งไม่ตรงกับผลนี้
   → การให้ Ω′ เลือกจำนวนเกรดเองโดยไม่มีเงื่อนไขจึงใช้ไม่ได้
   → **ทางแก้คือกติกาชั้นนอก θ ≤ Θ** (`docs/analysis/06-outer-rule.md`): เกรดจะถูกเว้นได้ก็ต่อเมื่อ
   มีช่องว่างที่กว้างพอรองรับ แล้วเลือก Ω′ สูงสุดจากการแบ่งที่ผ่านเงื่อนไขนี้ทุก N = 1…|L|
   |L| ยังเป็นค่าที่ผู้ใช้ป้อน

5. DP (SSE-optimal) ≠ Ω′-optimal — บน Table 3 exhaustive ชนะ DP ทุก k (เช่น k=2: 1.00 vs 0.22)
   เพราะ SSE กับ Ω′ ให้ partition คนละแบบ

---

## 4. คำถามที่ยังค้าง (Open decisions)
รายการที่เป็นปัจจุบันอยู่ใน `docs/analysis/04-goal-and-problem-definition.md` ข้อ 5
สถานะของสามข้อเดิมของหัวข้อนี้:
1. **Data**: ปิดแล้ว — ข้อมูลจริงคือ `data/wgp_manual.csv` (139 คะแนน ชุดเดียวกับ `file/input/221.xlsx`)
2. **k policy**: ปิดแล้ว — |L| เป็นค่าที่ป้อน ระบบเลือกจำนวนเกรดที่ใช้ด้วยกติกา θ ≤ Θ (`docs/analysis/06`)
3. **U, L, grade symbols**: ปัจจุบัน default U=100, L=0, เกรด A,B+,B,C+,C,D+,D,F (8 ตัว) — ยืนยัน

## 5. สถานะ (Status)
- [x] อ่าน+สรุปเปเปอร์ทั้ง 2 + โค้ดผู้ใช้
- [x] Implement `calculate_omega_prime()` ตรง Eq.(2)
- [x] Verify กับ Table 3 (A1=0.08, A2=0.22) — PASS
- [x] Exhaustive + DP partitioner + benchmark
- [x] Verify exhaustive ≥ DP — PASS
- [x] ข้อมูลจริง: `data/wgp_manual.csv` (139 คะแนน)
- [x] k policy: กติกาชั้นนอก θ ≤ Θ (`docs/analysis/06`)
- [x] ตัวหลักของวิธีใหม่: แพ็กเกจ `omega_ckmeans` (`docs/analysis/09`)

สถานะและงานถัดไปที่เป็นปัจจุบันอยู่ใน `docs/analysis/04` ข้อ 2 และข้อ 5

## 7. Tech Stack & UI Design (Web Application)
- **Architecture**: แยก 2 Services รันด้วย `docker-compose up -d --build` (Port 8000: Backend, Port 5173: Frontend)
- **Backend**: Python 3.11 (FastAPI, Uvicorn) + Pandas สำหรับประมวลผลข้อมูล
- **Frontend**: Vite + TypeScript (Vanilla, ไม่ใช้ Framework เพื่อความรวดเร็วและเบา)
- **UI Design Style**: 
  - **Modern Formal / Corporate Data Tool (ยุค 2019-2020s)**
  - พื้นหลังสีขาว/เทาอ่อน (`#f4f7f6`, `#ffffff`) ขอบเส้นเรียบง่าย (Solid Borders), ใช้เงาบางเบา (Subtle 1px Box-Shadow)
  - โทนสีเน้นความน่าเชื่อถือ: อักษรสีดำ/เทาเข้ม, สีไฮไลต์/ปุ่มกดใช้ "Corporate Blue" (`#0f62fe`)
  - **No AI Slop**: ไม่มีเอฟเฟกต์ Glassmorphism, ไม่มี Gradient ฉูดฉาด, ไม่มีขอบมนเกินจำเป็น (ใช้ 4px border-radius)
  - ภาษาไทยทั้งระบบ (รองรับการใช้งานจริงในบริบทการศึกษา/องค์กรไทย)

## 8. Development Rules

### Algorithm–Result–Trace Contract

เมื่อแก้ algorithm ต้องตรวจและอัปเดตส่วนที่เกี่ยวข้องเป็นชุดเดียวกัน ห้ามให้ผลคำนวณกับ
execution log อธิบายคนละเวอร์ชันของสูตร:

1. ถ้าเปลี่ยนเฉพาะวิธีค้นหา partition แต่ยังคืน `CPDResult` contract เดิม log เดิมสามารถใช้ต่อได้
2. ถ้าเปลี่ยนสูตร Ω′, ความหมายของค่า, หรือโครงสร้างผลลัพธ์ ต้องอัปเดตพร้อมกันทั้งหมด:
   - calculation ใน `calculate_omega_prime()` หรือ algorithm ที่เกี่ยวข้อง
   - `CPDResult` และ API result payload
   - formula explanation ใน `omega_trace_events()`
   - TypeScript types และ result rendering
   - CSV/XLSX export manifest
3. เมื่อเพิ่ม algorithm ใหม่ ต้องเพิ่ม method name, unique `trace` key, result entry และเรียก
   `omega_trace_events()` เพื่อให้ผลในตารางย้อนกลับไปยัง derivation ของวิธีนั้นได้
4. ห้าม merge algorithm change ถ้า log ยังแสดงสูตรหรือค่ากลางของเวอร์ชันเก่า
5. Tests ต้องยืนยันว่าค่า Ω1, Ω2, Ω3 และ Ω′ ใน result, execution log และ export ตรงกัน
