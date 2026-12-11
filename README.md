# Optimal CPD using 1D-Kmeans with Dynamic Programming

แบ่งค่าหนึ่งมิติ (เช่น ผลการประเมินการปฏิบัติงาน หรือผลการเรียน) ออกเป็นระดับ แบบที่ได้ค่า
**Ω′ (Omega prime)** สูงสุด โดยไม่ต้องลองทุกการแบ่ง

โครงการนี้ต่อยอดจาก **Ckmeans.1d.dp** (Wang & Song, 2011) ซึ่งใช้ dynamic programming หาการแบ่ง
1 มิติที่ withinss ต่ำสุด แล้วเปลี่ยน objective เป็น Ω′ ของงาน **Conditional Performance
Discretization (CPD)** (Banditwattanawong & Masdisornchote, PeerJ CS 2804, 2025, Eq. 2)
ตัววัดความไม่ลำเอียงแบบมีเงื่อนไขของการแบ่งระดับ

ในโค้ด วิธีนี้ชื่อ **DP-CPD** และอยู่ในแพ็กเกจ Python `omega_ckmeans`

## สิ่งที่วิธีนี้ทำ

ข้อมูลเข้าคือค่าชุดหนึ่ง ค่าสูงสุดและต่ำสุดที่เป็นไปได้ (U, L) และรายการระดับที่มีให้ใช้ |L|
(เช่น `A, B+, B, C+, C, D+, D, F`)

1. **ชั้นใน**: เมื่อกำหนดจำนวนกลุ่ม N จะได้การแบ่งที่ Ω′ สูงสุดจริงในบรรดาการแบ่งทั้งหมดที่ไม่แยกค่าที่เท่ากัน
   Ω′ ไม่ได้บวกกันทีละกลุ่มเหมือน withinss แต่เมื่อ N คงที่ Ω′ ขึ้นกับปริมาณเพียงสี่ตัว
   (ผลรวมช่องว่างที่จุดตัด, ผลรวมกำลังสองของความกว้างกลุ่ม, ความกว้างกลุ่มที่กว้างสุด และจำนวนจุดตัดที่กว้างพอ)
   DP จึงเดินบนสถานะของปริมาณเหล่านี้แทน
2. **ชั้นนอก (กติกา θ ≤ Θ)**: เลือกจำนวนระดับที่ใช้จริง N จาก 1 … |L| ระดับหนึ่งจะถูกเว้นไว้ได้ก็ต่อเมื่อ
   มีช่องว่างที่กว้างพอรองรับ ถ้าให้ Ω′ เลือก N เองโดยไม่มีเงื่อนไข ผลจะยุบเหลือกลุ่มเดียว (N = 1, Ω′ = 1)
   ในชุดทดสอบส่วนใหญ่
3. **กติกาเมื่อเสมอ**: Ω′ สูงกว่า → Ω3 สูงกว่า → withinss ต่ำกว่า → จุดตัดที่ค่าต่ำกว่า
   และนับจำนวนการแบ่งที่เสมอกันได้โดยไม่ต้องไล่ทุกแบบ
4. **วางตัวอักษรระดับ**: ระดับที่ไม่ได้ใช้ไปอยู่ที่ช่องว่างที่ผ่านเงื่อนไข

Ω′ ถูกเทียบแบบแน่นอน (เลขตรรกยะบนตารางจำนวนเต็ม ไม่ใช่ทศนิยม) ผลจึงไม่ขึ้นกับการปัดเศษ

ข้อรับประกันมีขอบเขต: Ω′ ที่ได้สูงสุดในบรรดาการแบ่งที่ผ่าน θ ≤ Θ และไม่แยกค่าที่เท่ากัน
วิธีอื่นอาจได้ Ω′ สูงกว่าด้วยการแบ่งที่ไม่ผ่านเงื่อนไขนี้ (พบ 3 จาก 810 ชุดข้อมูลจำลอง, `results/core/tables.md` ตาราง 7)
เวลาคำนวณเป็น pseudo-polynomial: ขึ้นกับช่วงของค่าหารด้วยความละเอียดของค่าด้วย ไม่ใช่จำนวนค่าอย่างเดียว

## โครงสร้างโปรเจกต์

| ที่อยู่ | เนื้อหา |
|---|---|
| `omega_ckmeans/` | แพ็กเกจของวิธีที่เสนอ (ใช้ numpy กับไลบรารีมาตรฐานเท่านั้น) |
| `omega_ckmeans/baselines.py` | วิธีเปรียบเทียบของงาน CPD เขียนใหม่แบบไม่มีความสุ่ม: WGF-CPD, K-CPD, PAM-CPD, M-CPD |
| `server.py` | Backend FastAPI ของเว็บ |
| `exhaustive.py` | ลองทุกการแบ่ง (brute force) เขียนแยกจากแพ็กเกจและเทียบ Ω′ แบบแม่นตรง ใช้ในเทสต์ การทดลอง และการตรวจซ้ำบนเว็บ |
| `web/` | Frontend Vite + TypeScript (ไม่ใช้ framework) |
| `tests/` | เทสต์ของแพ็กเกจและ backend (pytest) |
| `experiments/` | สคริปต์สร้างตารางและรูปของบทความ |
| `results/` | ผลการทดลองที่สร้างไว้แล้ว (`core/`, `extension/`, `figures/`) |
| `scripts/` | ตรวจแพ็กเกจเทียบกับต้นแบบ |
| `data/` | ข้อมูลทั้งหมด ดู [`data/README.md`](data/README.md) |
| `docs/analysis/` | บันทึกการวิเคราะห์ คำตัดสิน บทพิสูจน์ และผลตรวจ เริ่มที่ [`00-index.md`](docs/analysis/00-index.md) |
| `file/paper/` | PDF ของสองเปเปอร์ต้นทาง |
| `optimal_cpd_omega_prime.py`, `run_cpd_omega_prime.py`, `bin/`, `test_*.py` ที่ราก | โค้ดรุ่นก่อนแพ็กเกจ (คำนวณด้วย float) เก็บไว้อ้างอิง |

## รันเว็บแอป

ต้องมี Docker

```bash
docker compose up -d --build
```

- Frontend: <http://localhost:5173>
- Backend API: <http://localhost:8000> (เอกสาร API อัตโนมัติที่ `/docs`)

Frontend เมานต์โฟลเดอร์ `web/` และรีโหลดเองเมื่อแก้ไฟล์ ส่วน backend **ไม่มี auto-reload**
หลังแก้ `server.py` หรือ `omega_ckmeans/` ให้รีสตาร์ต:

```bash
docker compose restart backend
```

ถ้า backend ไม่ได้อยู่ที่ `http://localhost:8000` ให้ตั้ง `VITE_API_BASE_URL` ให้ frontend

### การใช้งานบนเว็บ

1. อัปโหลดไฟล์ `.csv` หรือ `.xlsx` ระบบหาคอลัมน์ค่าจากชื่อ (`score`, `scores`, `performance`, `value`, `total`, `คะแนน`)
   ถ้าไม่เจอจะใช้คอลัมน์ตัวเลขคอลัมน์สุดท้าย
2. ใส่รายการระดับคั่นด้วยจุลภาค เรียงจากสูงไปต่ำ เว็บใช้ U = 100 และ L = 0
3. ระบบตรวจข้อมูลก่อนรันด้วยเงื่อนไขเดียวกับ `grade()` (ค่าอยู่ในช่วง L–U, ทศนิยมไม่เกิน 4 ตำแหน่ง, |L| ≤ 2n′ + 1)
   และประเมินเวลาของ exhaustive search: ไม่เกิน 500,000 การแบ่งจะรันเลย, ไม่เกิน 20,000,000 ต้องกดยืนยัน,
   มากกว่านั้นข้ามการตรวจ การตรวจนี้ใช้ `exhaustive.py` และเทียบ Ω′ กับ DP-CPD แบบแม่นตรง
4. ผลที่ได้: Ω′ และ Ω1 / Ω2 / Ω3, ช่วงค่าของแต่ละระดับ, ระดับของแต่ละรายการ, การแบ่งที่เสมอกัน,
   รูปทีละขั้นของ DP-CPD และ execution log ที่ไล่ย้อนได้ทุกขั้น
5. ส่งออกผลเป็น CSV หรือ XLSX

### API

| Endpoint | ทำอะไร |
|---|---|
| `POST /api/preflight` | อ่านไฟล์ ตรวจข้อมูล และประเมินต้นทุนก่อนรัน (`file`, `labels`) |
| `POST /api/calculate/stream` | คำนวณ ส่งกลับเป็น NDJSON: event `log`, `result`, `error` (`file`, `labels`, `force_exhaustive`) |
| `POST /api/calculate` | เหมือนข้างบนแต่คืนเฉพาะผลสุดท้ายเป็น JSON |
| `POST /api/export` | แปลงผลเป็นไฟล์ CSV / XLSX |

## ใช้เป็นไลบรารี Python

ต้องใช้ Python 3.11 และ numpy (ทั้งโปรเจกต์ใช้ `requirements.txt`)

```python
from omega_ckmeans import check_input, grade, optimal_partition, evaluate_partition

# Table 3 ของเปเปอร์ CPD: 30 ค่า, U = 100, L = 0, 5 ระดับ
scores = [82, 80, 76, 75, 72, 70, 69, 69, 68, 68, 67, 65, 65, 62, 61, 59, 58,
          57, 57, 57, 56, 56, 55, 54, 53, 52, 52, 51, 50, 50]

# กติกาครบชุด: เลือก N, การแบ่ง และตัวอักษรระดับ
r = grade(scores, labels=["A", "B", "C", "D", "F"], U=100, L=0)
r.status            # 'ok' (หรือ 'cannot_grade' เมื่อ |L| > 2n′ + 1)
r.N, r.cuts         # 3, (5, 15)
r.group_labels      # ('B', 'C', 'D')
r.skipped_labels    # ('A', 'F')
r.skipped_gaps      # (0, 3): A อยู่ที่ช่องว่างบนสุด (γu), F ที่ช่องว่างล่างสุด (γl)
r.evaluation.omega_prime                                         # 0.3623
r.evaluation.omega1, r.evaluation.omega2, r.evaluation.omega3   # 1.0, 0.5714, 0.634
r.score_labels      # ระดับของแต่ละค่า ตามลำดับที่ใส่เข้าไป
r.warnings          # รหัสคำเตือน เช่น 'few_groups' (N < 3), 'omega_zero'

# Ω′ สูงสุดของทุก N ทั้งแบบผ่าน θ ≤ Θ และแบบไม่ใช้กติกา ได้จากการค้นรอบเดียวกัน
r = grade(scores, ["A", "B", "C", "D", "F"], 100, 0, best_without_rule=True)
r.per_n[1]["cuts"], r.per_n[1]["cuts_without_rule"]   # N = 2: None (ไม่มีการแบ่งที่ผ่าน), (11,)

# ตรวจข้อมูลเหมือน grade() แต่ไม่ค้นหา: ValueError เมื่อข้อมูลใช้ไม่ได้ (เช่น ค่าเกิน U)
c = check_input(scores, ["A", "B", "C", "D", "F"], U=100, L=0)
c.gradable, c.n_distinct, c.max_labels_supported   # True, 22, 45

# ชั้นในอย่างเดียว: k กลุ่มพอดี (เทียบได้กับ Ckmeans.1d.dp ที่รับ k)
optimal_partition(scores, k=3, num_labels=5, U=100, L=0).cuts    # (5, 15)

# Ω′ ของการแบ่งใดก็ได้ เช่น A2 ของเปเปอร์
evaluate_partition(scores, cuts=(4, 13), num_labels=5, U=100, L=0).omega_prime  # 0.2205
```

`cuts` คือตำแหน่งในค่าที่เรียงจากมากไปน้อย: จำนวนค่าที่อยู่เหนือจุดตัด

วิธีเปรียบเทียบอยู่ใน `omega_ckmeans.baselines`:

```python
from omega_ckmeans.baselines import cpd_loop, m_cpd

best, rounds = cpd_loop(scores, 5, 100, 0, "WGF-CPD")   # หรือ "K-CPD", "PAM-CPD"
method, best, per_method = m_cpd(scores, 5, 100, 0)
```

## เทสต์

```bash
pip install -r requirements-dev.txt
python -m pytest tests
```

รันจากรากของ repo ถ้าเครื่องไม่มี numpy ให้รันใน container ชั่วคราวจาก image ของ backend:

```bash
docker run --rm -v "$PWD":/app:ro -w /app -e PYTHONDONTWRITEBYTECODE=1 \
  optimal-cpd-1d-kmeans-with-dp-backend \
  sh -c 'pip install -q pytest && python -m pytest -q -p no:cacheprovider tests'
```

เทสต์ตรวจ Ω′ กับ Table 3 ของเปเปอร์ (A1 = 0.08, A2 = 0.22), เทียบผลกับ exhaustive search บนข้อมูลเล็กแบบสุ่ม,
ตรวจกติกาเมื่อเสมอ, ตัวอ่านข้อมูลสาธารณะ และผลของ backend

## ทำซ้ำผลการทดลอง

รันจากรากของ repo ทุกไฟล์ที่เขียนออกมาเหมือนเดิมทุกไบต์เมื่อรันซ้ำ ยกเว้น `timing.csv`

```bash
python experiments/core_tables.py                  # ตาราง 1–7 → results/core/
python experiments/core_tables.py --with-std1      # ลองทุกการแบ่งของ STD1 ด้วย (27,840,518 แบบ, หลายนาที)
python experiments/explore_public_data.py          # ดูข้อมูลสาธารณะ → results/extension/exploration*
python experiments/extension_tables.py uci         # ทีละส่วน: uci, ou, ou-int, stability, bounds, bounds-ou, large, case, tables
python experiments/figures.py                      # รูป 1–2 → results/figures/
```

ส่วนที่ใช้เวลานานคือ `bounds-ou`, `stability`, `ou` และ `large` รวมราว 9 นาทีใน container ของ backend
(`stability` รับ `--processes` ได้ไม่เกิน 4) ส่วนที่เหลือรวม `core_tables.py` ราว 2 นาที

ผลสรุปอ่านได้ที่ [`results/core/tables.md`](results/core/tables.md) และ
[`results/extension/tables.md`](results/extension/tables.md)

ตรวจแพ็กเกจเทียบกับต้นแบบใน `docs/analysis/proto/`:

```bash
python scripts/check_against_prototype.py
python scripts/check_baselines_against_prototype.py
```

## ข้อมูล

รายละเอียดและที่มาอยู่ใน [`data/README.md`](data/README.md) และ [`data/public/README.md`](data/public/README.md)

- `data/cpd_paper/`: EMP1, EMP2 (ผลการประเมินการปฏิบัติงาน) และ STD1, STD2 (ผลการเรียน) จากตาราง 4–7 ของเปเปอร์ CPD (CC BY 4.0)
- `data/public/`: UCI Student Performance และ Open University Learning Analytics Dataset (CC BY 4.0)
- `data/wgp_manual.csv`: ข้อมูลจริง 139 ค่า **ยังรอยืนยันสิทธิ์การเผยแพร่**
- `data/tc*.csv`: ข้อมูลสังเคราะห์ขนาดเล็กของโค้ดรุ่นก่อน

## เอกสารอ้างอิง

- Wang, H., & Song, M. (2011). Ckmeans.1d.dp: Optimal k-means clustering in one dimension by
  dynamic programming. *The R Journal*, 3(2), 29–33.
- Banditwattanawong, T., & Masdisornchote, M. (2025). Unbiased machine learning-assisted approach
  for conditional discretization of human performances. *PeerJ Computer Science*, 2804.
  https://doi.org/10.7717/peerj-cs.2804
