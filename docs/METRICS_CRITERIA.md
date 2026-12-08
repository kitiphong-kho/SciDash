# เกณฑ์การคำนวณ KPI บน SciDash

เอกสารนี้สรุปตรรกะจริงที่ใช้คำนวณแต่ละตัวชี้วัดบน dashboard อ้างอิงจากโค้ดปัจจุบัน หากมีการแก้ไขเกณฑ์ข้อใด **ต้องเพิ่ม entry ในส่วน [Changelog](#changelog) ท้ายไฟล์นี้ทุกครั้ง**

## 1. International Co-authors

ที่มาโค้ด: `scripts/scidash_core.py: normalize_scopus_entry` (สร้างฟิลด์ `affiliationCountries`); `app.js: hasForeignCoauthorAffiliation`

ใช้ฟิลด์ `affiliation-country` ที่ **Scopus ส่งมาให้ตรงๆ ต่อ affiliation แต่ละอัน** (ไม่ใช่การเดา) — เก็บเป็น `affiliationCountries` (list ประเทศไม่ซ้ำ) ต่อผลงาน 1 ชิ้นตอน sync:

1. ผลงานมีรายชื่อ country อย่างน้อย 1 ประเทศที่ไม่ใช่ `Thailand` (case-insensitive) → นับว่ามี international co-author
2. ถ้าไม่มีข้อมูล `affiliationCountries` เลย (ผลงานเก่าที่ sync ก่อนมีฟีเจอร์นี้) → fallback ไปใช้วิธีเดิม (keyword matching จากข้อความ affiliation ผ่าน `getAffiliationParts`, `isThaiAffiliation`, `isLikelyOrganization`)

**ไม่มีข้อจำกัดเรื่อง keyword matching อีกต่อไป** (แก้ไปแล้ว) เพราะใช้ country code จริงจาก Scopus โดยตรง ไม่ใช่การเดา

## 0. การจับคู่ผลงานกับรายชื่ออาจารย์ (matchedStaff) — พื้นฐานของทุกหัวข้อด้านบน

ที่มาโค้ด: `scripts/scidash_core.py` — `fetch_staff_publications`, `build_staff_query`, `author_matches_staff`, `fetch_affiliation_publications` → `detect_staff_matches`

ระบบดึงข้อมูลผลงานของอาจารย์แต่ละคนด้วย query `AUTHLASTNAME(นามสกุล) AND AFFIL(...)` ต่อ Scopus API — query นี้กรองแค่ **นามสกุล** ฝั่ง Scopus เอง ไม่กรองชื่อจริงด้วย ดังนั้นถ้ามีอาจารย์ 2 คนนามสกุลเดียวกัน (เช่น Anant Eungwanichayapant กับ Prapassorn Damrongkool Eungwanichayapant) ผลลัพธ์ที่ Scopus คืนมาจะเป็นชุดเดียวกันสำหรับทั้งคู่ — ต้องมีการตรวจสอบซ้ำในเครื่องด้วย `author_matches_staff` (เช็คนามสกุล + ชื่อ/initial จริงจาก author list ที่ Scopus คืนมา) ก่อนจะยืนยันว่าเป็นผลงานของคนนั้นจริง — ผลงานที่ไม่มี author คนไหนตรงกับ initial/ชื่อของอาจารย์คนนั้นจะถูกตัดทิ้งจากรายชื่อของอาจารย์คนนั้น (แต่ยังไปอยู่ถูกคนของอาจารย์อีกคนที่นามสกุลตรงกันจริง)

ใช้ `view=COMPLETE` (แทน `STANDARD`) ตอนเรียก Scopus Search API เพื่อให้ได้ author list เต็ม (พร้อมชื่อจริง ไม่ใช่แค่ initial ที่โดนตัดทอน) มาใช้ตรวจสอบได้แม่นยำขึ้น — ข้อแลกเปลี่ยนคือ `view=COMPLETE` จำกัด page size สูงสุดที่ 25 รายการ/request (STANDARD ได้ถึง 200) ทำให้ sync ใช้เวลานานขึ้นเล็กน้อย

## 2. Q1 / Quartile

ที่มาโค้ด: `scripts/scidash_core.py` — `extract_source_metric`, `quartile_from_percentile`

มาจาก Scopus CiteScore (Serial Title API) ไม่ได้คำนวณเอง:

1. ยิง Serial Title API **ครั้งเดียวต่อวารสาร** (ไม่ใช่ต่อผลงานหรือต่อปี) — response ที่ได้กลับมามีประวัติ CiteScore ย้อนหลังให้ครบทุกปีที่ Scopus เก็บไว้ (ปัจจุบันคือ ~5 ปีล่าสุด) อยู่แล้วในครั้งเดียว
2. **เลือกปี CiteScore ให้ตรงกับปีที่ผลงานนั้นตีพิมพ์จริง** (`extract_source_metric(payload, publication_year)`) — ถ้าปีนั้นมีอยู่ในประวัติที่ Scopus คืนมา ใช้ปีนั้นตรงๆ ถ้าไม่มี (เช่น ผลงานเก่ากว่าที่ Scopus เก็บ CiteScore ไว้) จะ fallback ไปใช้ปีล่าสุดที่สถานะ `Complete` แทน
3. หา percentile สูงสุดในบรรดา subject category ที่วารสารถูกจัดอยู่ในปีนั้น (เลือกค่าที่ดีที่สุด ถ้าอยู่หลายสาขา)
4. แปลง percentile → quartile:
   - ≥ 75 → **Q1**
   - ≥ 50 → **Q2**
   - ≥ 25 → **Q3**
   - ต่ำกว่านั้น → **Q4**
   - ไม่มีข้อมูล CiteScore → **NA**
5. KPI "Q1 / Total Publications" = (จำนวนที่ quartile = Q1) ÷ (จำนวนผลงานทั้งหมดที่กรองอยู่ตอนนั้น)

## 3. SDG (Sustainable Development Goals)

ที่มาโค้ด: `scripts/scidash_core.py` — `classify_sdgs`, `SDG_KEYWORDS`

เป็น rule-based keyword matching ไม่ใช่ AI classification:

1. รวมข้อความจาก title + journal name + publication type เป็นก้อนเดียว
2. เทียบกับ keyword list ของ SDG แต่ละข้อ — **ครอบคลุม 11 จาก 17 ข้อ**: SDG 2, 3, 4, 6, 7, 9, 11, 12, 13, 14, 15
3. พบ keyword ตรงกับ SDG ไหน → ติด SDG นั้น พร้อมเก็บคำที่ match ไว้ (สูงสุด 4 คำ)
4. แสดงผลสูงสุด **3 SDG ต่อผลงาน** แม้จะ match มากกว่านั้น

**ข้อจำกัด:** จับจาก title/journal name เท่านั้น ไม่ได้อ่าน abstract จึงพลาดงานที่เกี่ยวข้องจริงแต่ชื่อเรื่องไม่มีคำ keyword ตรง และไม่ครอบคลุม SDG 1, 5, 8, 10, 16, 17

## 4. การระบุ First และ Corresponding Author

ที่มาโค้ด: `scripts/scidash_core.py` — `classify_author_role`; `app.js` — `authorRoleLabels`, `getAuthorRoles`

- **First author**: เช็คว่าผู้แต่งคนแรกในลิสต์ (`authors[0]`) ตรงกับอาจารย์ที่ match หรือไม่ โดยต้องตรงทั้ง **นามสกุล + ชื่อ (หรืออย่างน้อย initial ของชื่อ)** ผ่านฟังก์ชัน `author_matches_staff` เดียวกับที่ใช้จับคู่ staff ทั่วทั้งระบบ → ตรง = `first_author`, ไม่ตรง = `co_author`
  - ⚠️ ข้อจำกัดที่เหลืออยู่: ถ้าอาจารย์ 2 ท่านนามสกุลเดียวกัน **และ** initial ชื่อขึ้นต้นตัวเดียวกัน (เช่น "Somchai Suwan" กับ "Somsri Suwan") ระบบยังแยกไม่ออก เพราะ heuristic ใช้แค่ first-initial ไม่ใช่ชื่อเต็ม (จุดร่วมกับการจับคู่ staff ทั่วทั้งระบบ ไม่ใช่แค่ role)
- **Corresponding author**: ดึงจาก **Scopus Abstract Retrieval API** (คนละ endpoint จาก Search API ที่ใช้ค้นหาผลงาน) — `scidash_core.py: request_abstract_retrieval`, `extract_corresponding_author_names`, `enrich_publications_with_corresponding_authors`
  1. ยิง Abstract Retrieval **1 ครั้งต่อผลงาน 1 ชิ้น** (เฉพาะผลงานที่มี matchedStaff เท่านั้น) เพื่อดึง block `correspondence` ซึ่ง Scopus ระบุชัดเจนว่าใครเป็น corresponding author (มีได้มากกว่า 1 คน)
  2. เทียบชื่อใน `correspondence` กับอาจารย์แต่ละคนที่ match ผ่าน `author_matches_staff` เดียวกับจุดอื่นๆ
  3. ถ้าตรง → เซ็ต role เป็น `corresponding_author` (ทับค่า first_author/co_author เดิม) ถ้าไม่ตรงหรือ Scopus ไม่มีข้อมูล correspondence เก็บไว้ → คงค่า first_author/co_author เดิมไว้
  - **ต้นทุน:** เพิ่ม API call อีก 1 ครั้ง/ผลงาน ทำให้ sync ใช้เวลานานขึ้นมาก จึงรันเฉพาะผลงานที่ถูก (re)fetch ในรอบ sync นั้นๆ เท่านั้น (full sync = ทุกผลงาน, incremental sync = เฉพาะช่วง 2 ปีล่าสุด) ไม่ทำย้อนหลังทั้งหมดทุกรอบ
  - **ข้อจำกัด:** ถ้า Scopus ไม่มีข้อมูล correspondence สำหรับผลงานนั้น (พบได้บ่อยในวารสารเก่าหรือวารสารท้องถิ่น) ระบบจะไม่ระบุ corresponding author ให้เลย ไม่ได้แปลว่าไม่มีคนเป็น corresponding author จริง
- **การกรองในหน้าเว็บ (ตัวกรอง "ผู้แต่ง" + "บทบาทผู้แต่ง")**: `app.js: getFilteredPublications` — เมื่อเลือกทั้งชื่ออาจารย์และ role พร้อมกัน ระบบจะเช็คว่า role นั้นเป็นของ**อาจารย์คนที่เลือกจริง** ไม่ใช่ของ staff คนอื่นที่ match อยู่ในผลงานเดียวกัน (ถ้าไม่ได้เลือกชื่ออาจารย์ จะเช็คว่ามี staff คนไหนก็ได้ในผลงานนั้นมี role ตรงที่เลือก)

## 5. ข้อมูลบรรณานุกรมสำหรับ export แบบ APA (volume / issue / pages / ตัวเอียงในชื่อเรื่อง)

**ตัวเอียงในชื่อเรื่อง (เช่น ชื่อวิทยาศาสตร์)** — `scidash_core.py: enrich_publications_with_crossref_italics`, `build_title_html`: Scopus ส่งชื่อเรื่องเป็นข้อความล้วน ไม่มีข้อมูลตัวเอียง จึงดึงชื่อเรื่องจาก Crossref (ด้วย DOI, ฟรี ไม่ต้องใช้ key) เอาเฉพาะ "คำที่เป็นตัวเอียง" มาใส่ `<i>` ลงบนชื่อเรื่องของ Scopus (ข้อความชื่อเรื่องไม่เปลี่ยน) เก็บเป็น `titleItalics` / `titleHtml`; แต่ละ DOI เช็ค Crossref แค่ครั้งเดียว (`crossrefChecked`) ไม่ซ้ำทุกรอบ sync
- เสริมด้วย **Global Names Finder** (`enrich_publications_with_scientific_names`, ฟรี ไม่ต้องใช้ key) ซึ่งหาชื่อวิทยาศาสตร์ในชื่อเรื่องแล้ว **ตรวจกับฐานข้อมูลอนุกรมวิธานจริง** (Catalogue of Life ฯลฯ) ไม่ใช่การเดาจากรูปแบบตัวอักษร — เก็บเป็น `titleSciNames`, เช็คแค่ครั้งเดียวต่อชื่อเรื่อง (`sciNamesChecked`)
  - ทำตัวเอียงเฉพาะชื่อ 2 คำขึ้นไป (binomial) หรือชื่อ 1 คำที่เป็นระดับ genus/subgenus ตามหลัก APA — family ขึ้นไปไม่ทำตัวเอียง
  - คำยกเว้น `SCIENTIFIC_NAME_EXCLUDE` (ปัจจุบัน: "Microbiota" — เป็นชื่อสกุลพืชจริงแต่ในชื่อเรื่องหมายถึง "Gut Microbiota") — เพิ่มคำได้ถ้าเจอกรณีทำตัวเอียงผิด
- ผล ณ 2026-10-20: 552 จาก 952 ชื่อเรื่องมีตัวเอียง (Crossref อย่างเดียวได้ 84)
- ข้อจำกัด: ไม่ถึง 100% — ควรให้คนตรวจก่อนส่งรายงานสำคัญ; ตัวเอียงจาก Crossref เป็นสไตล์ของสำนักพิมพ์ บางเรื่องจึงมี family/order เป็นตัวเอียงด้วย (เช่น *Lasiosphaeriaceae*)


ที่มาโค้ด: `scripts/scidash_core.py` — `extract_bibliographic_details`, `enrich_publications_with_corresponding_authors`; `app.js` — `formatApaCitation`, `exportApaDoc`, `copyApa`

- ดึง `volume`, `issue`, `pages` (หรือ `articleNumber` สำหรับวารสารที่ใช้เลขบทความแทนเลขหน้า เช่น Scientific Reports) จาก **response เดียวกัน** กับที่เรียกอยู่แล้วเพื่อหา corresponding author (Scopus Abstract Retrieval API, block `head.source.volisspag`) — ไม่ได้เพิ่ม API call ใหม่
- เพราะฉะนั้นข้อจำกัดเดียวกับ corresponding author ใช้ที่นี่ด้วย: **มีเฉพาะผลงานที่มี `matchedStaff`** และถูก (re)fetch ในรอบ sync นั้นๆ เท่านั้น ผลงานอื่น (เช่น affiliation-wide ที่ไม่ match กับอาจารย์คนไหนเลย) จะไม่มีฟิลด์เหล่านี้
- ปุ่ม "Copy APA citations" คัดลอกรายการอ้างอิง APA ลง clipboard เป็น rich text (ตัวเอียงยังอยู่เมื่อวางใน Word/Google Docs); เมนู Export → "APA citations as MS Word (.doc)" ดาวน์โหลดไฟล์ที่มีตัวเอียงชื่อวารสาร/volume และ hanging indent, "CSV" คือข้อมูลดิบ — ประกอบ citation จากฟิลด์ที่มี — ถ้าไม่มี `volume`/`pages`/`articleNumber` จะตัดส่วนนั้นออกจากข้อความ ไม่ใช่ error; เรียงปีใหม่ → เก่า (ภายในปีเรียงตามชื่อผู้แต่ง) และใส่เลขลำดับเริ่มที่ 1

---

## Changelog

การแก้ไขเกณฑ์ข้างต้นทุกครั้งต้องบันทึกที่นี่ (วันที่ / เกณฑ์ที่แก้ / เหตุผล)

### 2026-12-08
- **ดึงผลงานปีถัดไป (in press) และ Year range รองรับปีถัดไป** — ผู้ใช้ต้องการให้ SciDash รองรับปี 2027 และดึงบทความ in press ที่ Scopus มีข้อมูลแล้ว
  - ช่วงปีที่ sync ขยายถึงปีถัดไป: incremental = ปีที่แล้ว ถึง ปีหน้า, full = 4 ปีก่อน ถึง ปีหน้า
  - หน้าเว็บ: ตัวเลือก Year range มีถึงปีหน้าเสมอ แต่ช่วงเริ่มต้นยังเป็น 5 ปีล่าสุดถึงปีปัจจุบัน (ปีหน้าต้องเลือกเอง); กราฟ Publication Trend / SDGs Trend แสดงเฉพาะปีที่เลือก รวมปีที่ยังไม่มีผลงาน; KPI "records in ปี" ใช้ปีปลายของช่วงที่เลือก
- **Full sync อัตโนมัติทุก 1 ม.ค. และ 1 ก.ค.** — เดิม incremental refresh แค่ 2 ปีล่าสุด ผลงานเก่ากว่านั้นค้าง citation และไม่ได้ CiteScore ค่าสุดท้ายที่ Scopus ประกาศราวเดือนมิถุนายน

### 2026-10-20
- **เพิ่มข้อมูล volume/issue/pages สำหรับ export APA citation** (`scripts/scidash_core.py: extract_bibliographic_details`) — ผู้ใช้อยากเพิ่มปุ่ม export แบบ APA แต่ข้อมูลเดิมไม่มี volume/issue/page range เก็บไว้ (มีแค่ title/authors/journal/year/DOI) แก้โดยดึงฟิลด์เหล่านี้จาก response ของ Abstract Retrieval API ที่เรียกอยู่แล้วสำหรับ corresponding author (ไม่เพิ่ม API call ใหม่)
  - trade-off ที่ตกลงกันไว้: มีเฉพาะผลงานที่มี `matchedStaff` เท่านั้น (เหมือนข้อจำกัดเดิมของ corresponding author) แทนที่จะขยายไปทุกผลงานซึ่งจะเพิ่มเวลา sync และความเสี่ยงชน rate limit
  - เรียก SciDash เวอร์ชันนี้ว่า **Version 1**
- **เพิ่มตัวเอียงชื่อวิทยาศาสตร์ในชื่อเรื่องสำหรับ APA** (`enrich_publications_with_crossref_italics`) — ผู้ใช้ถามว่าทำไมชื่อวิทยาศาสตร์ไม่เป็นตัวเอียง ตรวจพบว่า Scopus (ทั้ง JSON และ XML) ไม่ส่ง markup ตัวเอียงมาเลย จึงดึงจาก Crossref แทน ได้ 84/952 ผลงาน; รอบแรกเพิ่มเวลา sync ประมาณ 2 นาที รอบต่อไปเช็คเฉพาะ DOI ใหม่
- **เพิ่ม Global Names Finder** (`enrich_publications_with_scientific_names`) — ผู้ใช้ถามหาวิธีที่แม่นยำกว่า Crossref; ตรวจชื่อกับฐานข้อมูลอนุกรมวิธานจริง เพิ่มเป็น 552/952 ชื่อเรื่อง ใช้เวลาประมาณ 40 วินาทีครั้งแรก

### 2026-09-15
- **แก้เกณฑ์ International Co-authors ให้ใช้ country code จริงจาก Scopus** (`scripts/scidash_core.py: normalize_scopus_entry` เพิ่มฟิลด์ `affiliationCountries`; `app.js: hasForeignCoauthorAffiliation`) — เดิมเดาจาก keyword matching (เช็คคำว่า "university"/"thailand" ในข้อความ affiliation) ผู้ใช้ถามว่าดึง country จริงได้ไหม ตรวจสอบพบว่า Scopus ส่ง `affiliation-country` มาให้ตรงๆ อยู่แล้วในข้อมูลที่ดึงมาอยู่แล้ว (ไม่ต้องเพิ่ม API call) แค่โค้ดเดิมทิ้งฟิลด์นี้ไป
  - เปลี่ยนมาเก็บ `affiliationCountries` (list ประเทศจริงจาก Scopus) ต่อผลงาน แล้วเช็คว่ามีประเทศอื่นนอกจาก Thailand ไหม แทนการเดาด้วย keyword
  - ผลเทียบกับข้อมูลจริง: keyword-based เดิมนับ 749 ผลงานเป็น international, ของจริง (country-based) คือ 716 ผลงาน (keyword เดิมนับเกินไป ~33 ผลงาน)
  - คง fallback ไปใช้ keyword matching ไว้เผื่อผลงานเก่าที่ sync ก่อนมีฟีเจอร์นี้ (ไม่มี `affiliationCountries`)

### 2026-09-14 (4)
- **แก้บั๊ก: ตัวกรอง "ผู้แต่ง" + "บทบาทผู้แต่ง" จับคู่ผิดคน** (`app.js: getFilteredPublications`) — ผู้ใช้แจ้งว่าเลือกกรอง Asst. Prof. Dr. Kitiphong Khongphinitbunjong + Corresponding author แล้วขึ้นผลงานที่จริงๆ อาจารย์ท่านอื่น (ที่ match อยู่ในผลงานเดียวกัน) เป็น corresponding author ไม่ใช่ Kitiphong
  - สาเหตุ: `matchesAuthor` และ `matchesAuthorRole` เดิมเช็คแยกกันคนละส่วน — แค่เช็คว่า "มี staff คนไหนก็ได้ตรงกับชื่อที่ค้น" AND "มี staff คนไหนก็ได้ (อาจคนละคน) มี role ตรงที่เลือก" ไม่ได้บังคับว่าต้องเป็นคนเดียวกัน
  - แก้โดยให้ role filter เช็คเฉพาะ staff ที่ตรงกับชื่อในตัวกรอง "ผู้แต่ง" เท่านั้น
  - ทดสอบกับข้อมูลจริง: filter "Kitiphong" + "corresponding_author" จาก 11 ผลงาน (ผิด) เหลือ 2 ผลงาน (ถูกต้อง)

### 2026-09-14 (3)
- **เพิ่มเกณฑ์ Corresponding author** (`scripts/scidash_core.py: request_abstract_retrieval`, `extract_corresponding_author_names`, `enrich_publications_with_corresponding_authors`) — เดิมไม่มีข้อมูลรองรับเลย (ดูหัวข้อที่ 4 เดิม) แก้โดยดึงจาก Scopus Abstract Retrieval API เพิ่ม (คนละ endpoint จาก Search API) ยิง 1 ครั้ง/ผลงาน เฉพาะผลงานที่ (re)fetch ในรอบ sync นั้น เพื่อคุมต้นทุน API
  - เพิ่ม dropdown option "Co-author" ใน `index.html` ด้วย (ค่านี้มีอยู่แล้วใน data แต่ dropdown ไม่เคยมีตัวเลือกให้กรอง)
  - full re-sync แรกหลังแก้: 374 จาก 705 matched-staff role ถูกระบุเป็น corresponding_author

### 2026-09-14 (2)
- **แก้บั๊กสำคัญ: การจับคู่ผลงานข้ามคนสำหรับอาจารย์นามสกุลซ้ำ** (`scripts/scidash_core.py: fetch_staff_publications`, `request_scopus`) — ผู้ใช้แจ้งว่า Asst. Prof. Dr. Anant Eungwanichayapant มีผลงานที่ไม่ใช่ของตัวเองปรากฏอยู่ ตรวจสอบพบว่า query `AUTHLASTNAME(...)` ที่ยิงต่อ Scopus กรองแค่นามสกุล ไม่กรองชื่อจริง ทำให้ผลงานของ Asst. Prof. Dr. Prapassorn Damrongkool Eungwanichayapant (นามสกุลเดียวกัน) ถูกนับซ้ำเป็นของ Anant ด้วยทั้งหมด (ยืนยันด้วยการยิง query ตรงและดู view=COMPLETE เห็นชัดว่า author จริงคือ Prapassorn ไม่ใช่ Anant)
  - เปลี่ยน `view` จาก `STANDARD` เป็น `COMPLETE` เพื่อได้ author list เต็ม (มีชื่อจริง ไม่ใช่แค่ initial ที่ถูกตัดทอน)
  - เพิ่มการตรวจสอบซ้ำในเครื่องด้วย `author_matches_staff` ก่อนยืนยันว่าเป็นผลงานของอาจารย์คนนั้นจริง ถ้าไม่มี author คนไหนตรงชื่อ/initial เลย จะตัดออกจากรายชื่อของอาจารย์คนนั้น
  - ผลข้างเคียง: `view=COMPLETE` จำกัด page size 25/request (เดิม 200) sync ใช้เวลานานขึ้น จึงลด `page_size` ใน `sync_scopus.py` จาก 100 เหลือ 25
  - ต้องรัน full re-sync ใหม่ทั้งหมด (ไม่ใช่แค่ recompute ในเครื่อง) เพราะ query ที่ยิงไป Scopus เปลี่ยน ไม่ใช่แค่ post-processing

### 2026-09-14
- สร้างเอกสารนี้ สรุปเกณฑ์ที่ใช้อยู่จริงในโค้ด ณ ขณะนั้น (ยังไม่มีการแก้ไขเกณฑ์ใดๆ)
- บันทึกข้อจำกัดที่พบ: Corresponding author filter ยังไม่มีข้อมูลรองรับจริง, SDG ครอบคลุมแค่ 11/17 ข้อ, International co-author ใช้ keyword matching ไม่ใช่ country code จริง
- **แก้เกณฑ์ First author** (`scripts/scidash_core.py: classify_author_role`): เดิมเช็คแค่นามสกุลของผู้แต่งคนแรกตรงกับอาจารย์ไหม ทำให้อาจารย์ 2 ท่านนามสกุลเดียวกันถูกระบุ first author ผิดคนได้ — เปลี่ยนมาเช็คนามสกุล + ชื่อ/initial ผ่าน `author_matches_staff` (ฟังก์ชันเดียวกับที่ใช้จับคู่ staff ทั่วระบบ) เหตุผล: ผู้ใช้แจ้งว่าอาจารย์บางท่านนามสกุลซ้ำกัน ทำให้ผลลัพธ์ First author คลาดเคลื่อน
  - ยังเหลือ residual limitation: นามสกุลซ้ำ + initial ชื่อขึ้นต้นตัวเดียวกัน ยังแยกไม่ออก (ดูรายละเอียดในหัวข้อที่ 4 ด้านบน)
