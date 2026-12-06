"""Generate synthetic, clearly-marked SAMPLE certificates with known values.

These are test fixtures for vision.py — fictional people, no seals or emblems, and a
"SAMPLE – NOT A REAL DOCUMENT" watermark on every image. Run:
    python evals/certificates/make_samples.py
Writes evals/certificates/*.png and labels.json (the expected extraction for each image).
"""
import json
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# expected = what vision.extract_fields should return (None = not on the document)
SAMPLES = [
    dict(file="01_income_up_clean.png", kind="INCOME CERTIFICATE", state="Uttar Pradesh",
         lines=["Name: Sunita Devi", "Gender: Female", "Age: 34 years",
                "Annual family income: Rs 1,20,000 (One lakh twenty thousand only)"],
         expected=dict(age=34, annual_income=120000, category=None, state="Uttar Pradesh", gender="Female")),
    dict(file="02_caste_rajasthan_sc.png", kind="CASTE CERTIFICATE", state="Rajasthan",
         lines=["Name: Ramesh Kumar Meghwal", "Gender: Male", "Caste: Meghwal",
                "Category: Scheduled Caste (SC)"],
         expected=dict(age=None, annual_income=None, category="SC", state="Rajasthan", gender="Male")),
    dict(file="03_domicile_delhi.png", kind="DOMICILE CERTIFICATE", state="Delhi",
         lines=["Name: Farah Khan", "Gender: Female", "Age: 41",
                "Resident of NCT of Delhi since 2009"],
         expected=dict(age=41, annual_income=None, category=None, state="Delhi", gender="Female")),
    dict(file="04_income_mh_lakh.png", kind="INCOME CERTIFICATE", state="Maharashtra",
         lines=["Name: Ganesh Patil", "Gender: Male", "Age: 52 years",
                "Total annual income of the family: Rs 2.4 lakh"],
         expected=dict(age=52, annual_income=240000, category=None, state="Maharashtra", gender="Male")),
    dict(file="05_obc_up.png", kind="OBC CERTIFICATE (NON-CREAMY LAYER)", state="Uttar Pradesh",
         lines=["Name: Pooja Yadav", "Gender: Female", "Caste: Yadav",
                "Category: Other Backward Class (OBC)"],
         expected=dict(age=None, annual_income=None, category="OBC", state="Uttar Pradesh", gender="Female")),
    dict(file="06_ews_rajasthan.png", kind="EWS CERTIFICATE", state="Rajasthan",
         lines=["Name: Ankit Sharma", "Gender: Male", "Age: 22 years",
                "Category: Economically Weaker Section (EWS)",
                "Gross annual family income: Rs 6,50,000"],
         expected=dict(age=22, annual_income=650000, category="EWS", state="Rajasthan", gender="Male")),
    dict(file="07_income_blurred.png", kind="INCOME CERTIFICATE", state="Maharashtra", blur=1.6,
         lines=["Name: Kavita Jadhav", "Gender: Female", "Age: 29 years",
                "Annual family income: Rs 95,000"],
         expected=dict(age=29, annual_income=95000, category=None, state="Maharashtra", gender="Female")),
    dict(file="08_st_tilted.png", kind="CASTE CERTIFICATE", state="Rajasthan", rotate=4,
         lines=["Name: Lalita Meena", "Gender: Female", "Caste: Meena",
                "Category: Scheduled Tribe (ST)"],
         expected=dict(age=None, annual_income=None, category="ST", state="Rajasthan", gender="Female")),
    dict(file="09_income_words_only.png", kind="INCOME CERTIFICATE", state="Uttar Pradesh",
         lines=["Name: Mohd. Irfan", "Gender: Male",
                "The annual income of the family is Rupees Eighty Thousand only."],
         expected=dict(age=None, annual_income=80000, category=None, state="Uttar Pradesh", gender="Male")),
    dict(file="10_low_contrast.png", kind="INCOME CERTIFICATE", state="Delhi", contrast=True,
         lines=["Name: Rekha Rani", "Gender: Female", "Age: 63 years",
                "Annual family income: Rs 72,000"],
         expected=dict(age=63, annual_income=72000, category=None, state="Delhi", gender="Female")),
    dict(file="11_noisy_scan.png", kind="CASTE CERTIFICATE", state="Maharashtra", noise=True,
         lines=["Name: Sandeep Kamble", "Gender: Male", "Category: Scheduled Caste (SC)"],
         expected=dict(age=None, annual_income=None, category="SC", state="Maharashtra", gender="Male")),
    dict(file="12_monthly_income.png", kind="INCOME CERTIFICATE", state="Uttar Pradesh",
         lines=["Name: Shabnam Bano", "Gender: Female", "Age: 38 years",
                "Monthly income of the family: Rs 9,000"],
         expected=dict(age=38, annual_income=108000, category=None, state="Uttar Pradesh", gender="Female"),
         note="Tests conversion from monthly to annual income (9,000 x 12)."),
]


def render(spec, rng):
    w, h = 1000, 720
    img = Image.new("RGB", (w, h), (250, 248, 240))
    d = ImageDraw.Draw(img)
    title, body, small = (ImageFont.truetype(BOLD, 30), ImageFont.truetype(FONT, 24),
                          ImageFont.truetype(FONT, 18))
    d.rectangle([20, 20, w - 20, h - 20], outline=(60, 60, 60), width=3)
    d.text((w // 2, 60), f"Government of {spec['state']}", font=body, fill="black", anchor="mm")
    d.text((w // 2, 110), spec["kind"], font=title, fill="black", anchor="mm")
    d.text((60, 160), f"Certificate No: SAMPLE/{rng.randint(10000, 99999)}/2026", font=small, fill="black")
    y = 220
    for line in spec["lines"]:
        d.text((60, y), line, font=body, fill="black")
        y += 50
    d.text((60, h - 110), f"Issued by: Tehsildar (sample), {spec['state']}", font=small, fill="black")
    d.text((60, h - 80), "Date of issue: 15/10/2026", font=small, fill="black")

    mark = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    md = ImageDraw.Draw(mark)
    md.text((w // 2, h // 2), "SAMPLE – NOT A REAL DOCUMENT", font=ImageFont.truetype(BOLD, 46),
            fill=(200, 0, 0, 70), anchor="mm")
    img = Image.alpha_composite(img.convert("RGBA"), mark.rotate(20, center=(w // 2, h // 2))).convert("RGB")

    if spec.get("contrast"):
        img = Image.eval(img, lambda v: 150 + v * 90 // 255)
    if spec.get("noise"):
        px = img.load()
        for _ in range(60000):
            x, yy = rng.randrange(w), rng.randrange(h)
            g = rng.randint(90, 200)
            px[x, yy] = (g, g, g)
    if spec.get("blur"):
        img = img.filter(ImageFilter.GaussianBlur(spec["blur"]))
    if spec.get("rotate"):
        img = img.rotate(spec["rotate"], expand=True, fillcolor=(255, 255, 255))
    return img


def main():
    rng = random.Random(7)
    labels = []
    for spec in SAMPLES:
        render(spec, rng).save(HERE / spec["file"])
        labels.append({"file": spec["file"], "expected": spec["expected"], "note": spec.get("note", "")})
    (HERE / "labels.json").write_text(json.dumps(labels, indent=2), encoding="utf-8")
    print(f"wrote {len(labels)} sample certificates to {HERE}")


if __name__ == "__main__":
    main()
