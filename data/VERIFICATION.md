# Scheme verification checklist

Each scheme's rules were written from official sources but simplified. Before calling the data
*verified*, open the source, compare every rule (age, income, category, state, conditions) and
then set `verification.status` to `verified` with `checked_on` and `checked_against` in `data/schemes.json`.
Run `python validate_data.py` and `python -m pytest tests -q` after every edit.

Progress: 17 / 104 checked.

## Central (65)

- [ ] `pm-kisan` PM-KISAN — [source](https://pmkisan.gov.in)
- [ ] `pm-kmy` Pradhan Mantri Kisan Maandhan Yojana (PM-KMY) — [source](https://maandhan.in)
- [ ] `pmfby` Pradhan Mantri Fasal Bima Yojana (PMFBY) — [source](https://pmfby.gov.in)
- [ ] `kcc` Kisan Credit Card (KCC) — [source](https://www.myscheme.gov.in/schemes/kcc)
- [ ] `pm-kusum-b` PM-KUSUM (Component B) – Solar Pumps — [source](https://pmkusum.mnre.gov.in)
- [ ] `soil-health-card` Soil Health Card Scheme — [source](https://soilhealth.dac.gov.in)
- [ ] `pmmsy` Pradhan Mantri Matsya Sampada Yojana (PMMSY) — [source](https://pmmsy.dof.gov.in)
- [ ] `nlm-entrepreneurship` National Livestock Mission – Entrepreneurship — [source](https://nlm.udyamimitra.in)
- [ ] `ab-pmjay` Ayushman Bharat PM-JAY — [source](https://pmjay.gov.in)
- [x] `ayushman-vay-vandana` Ayushman Vay Vandana Card — [source](https://www.nha.gov.in) — spot-checked 2026-12-06
- [ ] `pmmvy` Pradhan Mantri Matru Vandana Yojana (PMMVY) — [source](https://pmmvy.wcd.gov.in)
- [ ] `jsy` Janani Suraksha Yojana (JSY) — [source](https://nhm.gov.in)
- [ ] `apy` Atal Pension Yojana (APY) — [source](https://www.pfrda.org.in)
- [ ] `pm-sym` Pradhan Mantri Shram Yogi Maandhan (PM-SYM) — [source](https://maandhan.in)
- [ ] `eshram` e-Shram Card — [source](https://eshram.gov.in)
- [ ] `pmsby` Pradhan Mantri Suraksha Bima Yojana (PMSBY) — [source](https://jansuraksha.gov.in)
- [ ] `pmjjby` Pradhan Mantri Jeevan Jyoti Bima Yojana (PMJJBY) — [source](https://jansuraksha.gov.in)
- [ ] `pmjdy` Pradhan Mantri Jan Dhan Yojana (PMJDY) — [source](https://pmjdy.gov.in)
- [x] `pm-old-age-pension` Pradhan Mantri Vridhavastha Pension Yojana (formerly IGNOAPS) — [source](https://nsap.nic.in) — spot-checked 2026-12-06
- [ ] `ignwps` Indira Gandhi National Widow Pension Scheme (IGNWPS) — [source](https://nsap.nic.in)
- [ ] `igndps` Indira Gandhi National Disability Pension Scheme (IGNDPS) — [source](https://nsap.nic.in)
- [ ] `rashtriya-vayoshri` Rashtriya Vayoshri Yojana — [source](https://socialjustice.gov.in)
- [ ] `scss` Senior Citizens Savings Scheme (SCSS) — [source](https://www.indiapost.gov.in)
- [ ] `pmgkay` PM Garib Kalyan Anna Yojana (PMGKAY) — [source](https://nfsa.gov.in)
- [ ] `pmuy` Pradhan Mantri Ujjwala Yojana (PMUY) — [source](https://pmuy.gov.in)
- [x] `pmay-u-2` Pradhan Mantri Awas Yojana – Urban 2.0 — [source](https://pmaymis.gov.in/PMAYMIS2_2024/) — spot-checked 2026-12-06
- [ ] `pmay-g` Pradhan Mantri Awas Yojana – Gramin — [source](https://pmayg.nic.in)
- [ ] `pm-surya-ghar` PM Surya Ghar: Muft Bijli Yojana — [source](https://pmsuryaghar.gov.in)
- [ ] `ssy` Sukanya Samriddhi Yojana (SSY) — [source](https://www.indiapost.gov.in)
- [ ] `nps-vatsalya` NPS Vatsalya — [source](https://www.pfrda.org.in)
- [ ] `day-nrlm` DAY-NRLM (Self-Help Groups) — [source](https://aajeevika.gov.in)
- [ ] `pm-poshan` PM POSHAN (Mid-Day Meal) — [source](https://pmposhan.education.gov.in)
- [x] `vb-g-ram-g` VB-G RAM G (rural employment guarantee, replaced MGNREGA) — [source](https://rural.gov.in) — spot-checked 2026-12-06
- [x] `pm-internship` Prime Minister's Internship Scheme (PMIS) — [source](https://www.myscheme.gov.in/schemes/pmis) — spot-checked 2026-12-06
- [ ] `pmkvy` Pradhan Mantri Kaushal Vikas Yojana (PMKVY 4.0) — [source](https://www.msde.gov.in)
- [ ] `ddu-gky` Deen Dayal Upadhyaya Grameen Kaushalya Yojana (DDU-GKY) — [source](https://kaushal.rural.gov.in)
- [ ] `naps` National Apprenticeship Promotion Scheme (NAPS) — [source](https://www.apprenticeshipindia.gov.in)
- [x] `pm-svanidhi` PM SVANidhi — [source](https://pmsvanidhi.mohua.gov.in) — spot-checked 2026-12-06
- [ ] `pm-vishwakarma` PM Vishwakarma — [source](https://pmvishwakarma.gov.in)
- [ ] `mudra` Pradhan Mantri MUDRA Yojana (PMMY) — [source](https://www.mudra.org.in)
- [ ] `stand-up-india` Stand-Up India — [source](https://www.standupmitra.in)
- [ ] `pmegp` PM Employment Generation Programme (PMEGP) — [source](https://www.kviconline.gov.in/pmegpeportal)
- [ ] `udid` Unique Disability ID (UDID) Card — [source](https://www.swavlambancard.gov.in)
- [ ] `adip` ADIP Scheme (Aids & Appliances for PwD) — [source](https://depwd.gov.in)
- [ ] `pre-matric-pwd` Pre-Matric Scholarship for Students with Disabilities — [source](https://depwd.gov.in)
- [ ] `post-matric-pwd` Post-Matric Scholarship for Students with Disabilities — [source](https://depwd.gov.in)
- [ ] `smile-transgender` SMILE – Support for Transgender Persons — [source](https://transgender.dosje.gov.in)
- [ ] `post-matric-sc` Post-Matric Scholarship for SC Students — [source](https://socialjustice.gov.in)
- [ ] `pre-matric-sc` Pre-Matric Scholarship for SC Students (Class 9–10) — [source](https://socialjustice.gov.in)
- [ ] `post-matric-st` Post-Matric Scholarship for ST Students — [source](https://tribal.nic.in)
- [ ] `pre-matric-st` Pre-Matric Scholarship for ST Students (Class 9–10) — [source](https://tribal.nic.in)
- [ ] `pm-yasasvi-post` PM YASASVI Post-Matric Scholarship (OBC/EBC/DNT) — [source](https://socialjustice.gov.in)
- [ ] `pm-yasasvi-pre` PM YASASVI Pre-Matric Scholarship (OBC/EBC/DNT, Class 9–10) — [source](https://socialjustice.gov.in)
- [ ] `top-class-sc` Scholarship for Top Class Education for SC Students — [source](https://socialjustice.gov.in)
- [ ] `nos-sc` National Overseas Scholarship for SC Students — [source](https://socialjustice.gov.in)
- [ ] `nfsc` National Fellowship for SC Students (PhD) — [source](https://socialjustice.gov.in)
- [ ] `pre-matric-minority` Pre-Matric Scholarship for Minorities (Class 9–10) — [source](https://www.minorityaffairs.gov.in)
- [ ] `post-matric-minority` Post-Matric Scholarship for Minorities — [source](https://www.minorityaffairs.gov.in)
- [ ] `mcm-minority` Merit-cum-Means Scholarship for Minorities (professional courses) — [source](https://www.minorityaffairs.gov.in)
- [ ] `csss` Central Sector Scheme of Scholarship for College Students — [source](https://www.education.gov.in)
- [ ] `nmmss` National Means-cum-Merit Scholarship (NMMSS) — [source](https://www.education.gov.in)
- [ ] `ishan-uday` Ishan Uday Scholarship (North-East) — [source](https://www.ugc.gov.in)
- [ ] `pragati-aicte` AICTE Pragati Scholarship for Girls — [source](https://www.aicte-india.org)
- [ ] `saksham-aicte` AICTE Saksham Scholarship (specially-abled) — [source](https://www.aicte-india.org)
- [x] `pm-vidyalaxmi` PM Vidyalaxmi (education loans) — [source](https://www.education.gov.in) — spot-checked 2026-12-06

## Uttar Pradesh (11)

- [x] `up-kanya-sumangala` Mukhyamantri Kanya Sumangala Yojana — [source](https://mksy.up.gov.in) — spot-checked 2026-12-06
- [x] `up-old-age-pension` UP Vridhavastha Pension Yojana — [source](https://sspy-up.gov.in) — spot-checked 2026-12-06
- [ ] `up-widow-pension` UP Nirashrit Mahila Pension (Widow Pension) — [source](https://sspy-up.gov.in)
- [ ] `up-divyang-pension` UP Divyang Pension Yojana — [source](https://sspy-up.gov.in)
- [x] `up-samuhik-vivah` Mukhyamantri Samuhik Vivah Yojana — [source](https://cmsvy.upsdc.gov.in) — spot-checked 2026-12-06
- [ ] `up-abhyudaya` Mukhyamantri Abhyuday Yojana — [source](https://abhyuday.up.gov.in)
- [ ] `up-dashmottar-sc-st` UP Post-Matric (Dashmottar) Scholarship – SC/ST — [source](https://scholarship.up.gov.in)
- [ ] `up-dashmottar-other` UP Post-Matric (Dashmottar) Scholarship – General/OBC/Minority — [source](https://scholarship.up.gov.in)
- [ ] `up-cm-yuva` Mukhyamantri Yuva Udyami Vikas Abhiyan (CM-YUVA) — [source](https://cmyuva.iid.org.in)
- [ ] `up-tablet-smartphone` Swami Vivekanand Yuva Sashaktikaran Yojana (free tablet/smartphone) — [source](https://digishakti.up.gov.in)
- [ ] `up-krishak-durghatna` Mukhyamantri Krishak Durghatna Kalyan Yojana — [source](https://mkdky.up.gov.in)

## Delhi (7)

- [x] `delhi-laxmi` Delhi Laxmi Yojana (formerly Mahila Samriddhi Yojana) — [source](https://www.businesstoday.in/india/story/delhi-laxmi-yojana-who-can-get-rs2500-every-month-govt-unveils-final-eligibility-rules-542725-2026-07-14) — spot-checked 2026-12-06
- [ ] `delhi-old-age` Delhi Old Age Pension (Financial Assistance to Senior Citizens) — [source](https://socialwelfare.delhi.gov.in)
- [ ] `delhi-women-distress` Delhi Pension for Women in Distress — [source](https://wcd.delhi.gov.in)
- [ ] `delhi-disability-pension` Delhi Disability Pension — [source](https://socialwelfare.delhi.gov.in)
- [ ] `delhi-ladli` Delhi Ladli Scheme — [source](https://wcd.delhi.gov.in)
- [ ] `delhi-pink-pass` Free Bus Travel for Women (Pink Saheli card) — [source](https://transport.delhi.gov.in)
- [x] `delhi-ayushman-vay-vandana` Ayushman Vay Vandana – Delhi (Rs 10 lakh) — [source](https://www.business-standard.com/health/ayushman-vay-vandana-health-cover-10-lakh-senior-citizens-delhi-125042800781_1.html) — spot-checked 2026-12-06

## Maharashtra (12)

- [x] `mh-ladki-bahin` Mukhyamantri Majhi Ladki Bahin Yojana — [source](https://myscheme.gov.in/schemes/mmlby) — spot-checked 2026-12-06
- [ ] `mh-annapurna` Mukhyamantri Annapurna Yojana — [source](https://mahafood.gov.in)
- [ ] `mh-namo-shetkari` Namo Shetkari Mahasanman Nidhi — [source](https://nsmny.mahait.org)
- [ ] `mh-mjpjay` Mahatma Jyotirao Phule Jan Arogya Yojana (MJPJAY) — [source](https://www.jeevandayee.gov.in)
- [ ] `mh-lek-ladki` Lek Ladki Yojana — [source](https://womenchild.maharashtra.gov.in)
- [x] `mh-sanjay-gandhi` Sanjay Gandhi Niradhar Anudan Yojana — [source](https://sas.mahait.org) — spot-checked 2026-12-06
- [x] `mh-shravanbal` Shravanbal Seva Rajya Nivruttivetan Yojana — [source](https://sas.mahait.org) — spot-checked 2026-12-06
- [ ] `mh-shahu-maharaj` Rajarshi Chhatrapati Shahu Maharaj Shikshan Shulkh Shishyavrutti — [source](https://mahadbt.maharashtra.gov.in)
- [ ] `mh-yuva-karya` Mukhyamantri Yuva Karya Prashikshan Yojana — [source](https://rojgar.mahaswayam.gov.in)
- [ ] `mh-gopinath-munde` Gopinath Munde Shetkari Apghat Suraksha Sanugrah Anudan — [source](https://krishi.maharashtra.gov.in)
- [ ] `mh-magel-tyala-saur` Magel Tyala Saur Krushi Pump Yojana — [source](https://www.mahadiscom.in)
- [ ] `mh-ramai-awas` Ramai Awas Yojana — [source](https://sjsa.maharashtra.gov.in)

## Rajasthan (9)

- [x] `rj-maa-yojana` Mukhyamantri Ayushman Arogya (MAA) Yojana — [source](https://www.bankbazaar.com/health-insurance/mukhyamantri-ayushman-arogya-yojana.html) — spot-checked 2026-12-06
- [x] `rj-old-age-pension` Mukhyamantri Vridhjan Samman Pension Yojana — [source](https://ssp.rajasthan.gov.in) — spot-checked 2026-12-06
- [ ] `rj-ekal-nari` Mukhyamantri Ekal Nari Samman Pension Yojana — [source](https://ssp.rajasthan.gov.in)
- [ ] `rj-disability-pension` Mukhyamantri Vishesh Yogyajan Samman Pension Yojana — [source](https://ssp.rajasthan.gov.in)
- [ ] `rj-kalibai-scooty` Kali Bai Bheel Meritorious Girl Student Scooty Yojana — [source](https://hte.rajasthan.gov.in)
- [ ] `rj-anuprati` Mukhyamantri Anuprati Coaching Yojana — [source](https://sje.rajasthan.gov.in)
- [ ] `rj-yuva-sambal` Mukhyamantri Yuva Sambal Yojana (unemployment allowance) — [source](https://employment.livelihood.rajasthan.gov.in)
- [ ] `rj-kisan-samman` Mukhyamantri Kisan Samman Nidhi — [source](https://rajkisan.rajasthan.gov.in)
- [ ] `rj-kanyadan` Mukhyamantri Kanyadan Yojana — [source](https://sje.rajasthan.gov.in)
