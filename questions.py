"""How each profile field is asked as a follow-up question (English master text).

kind:
    "yes_no"  -> True / False
    "choice"  -> one of `options`
    "number"  -> int/float between `min` and `max`
The app can translate `text` / `help` with Gemini; the field, kind and options never change,
so translation can't affect eligibility.
"""
from vocab import MARITAL_STATUSES, STUDY_LEVELS

QUESTIONS = {
    # ---- the person's situation
    "marital_status": {"kind": "choice", "options": MARITAL_STATUSES,
                       "text": "What is your marital status?"},
    "study_level": {"kind": "choice", "options": STUDY_LEVELS,
                    "text": "Are you currently studying? If yes, in which class or course?"},
    "disability_percent": {"kind": "number", "min": 0, "max": 100, "step": 1, "unit": "%",
                           "text": "Do you have a disability? If yes, enter the percentage written "
                                   "on your disability certificate.",
                           "no_label": "No disability", "no_value": 0},
    "is_pregnant_or_lactating": {"kind": "yes_no",
                                 "text": "Are you pregnant or breastfeeding a baby right now?"},
    "is_minority": {"kind": "yes_no",
                    "text": "Do you belong to a minority community "
                            "(Muslim, Christian, Sikh, Buddhist, Jain or Parsi)?"},
    "years_in_state": {"kind": "number", "min": 0, "max": 100, "step": 1, "unit": "years",
                       "text": "For how many years have you lived in this state?"},
    "children_in_family": {"kind": "number", "min": 0, "max": 15, "step": 1,
                           "text": "How many children are there in the family?"},

    # ---- money, work and documents
    "bpl_card": {"kind": "yes_no",
                 "text": "Does your family have a BPL, Antyodaya or priority-household ration card?"},
    "income_tax_payer": {"kind": "yes_no",
                         "text": "Does anyone in your family pay income tax?"},
    "govt_employee_in_family": {"kind": "yes_no",
                                "text": "Is anyone in your family a regular government employee "
                                        "or government pensioner?"},
    "epf_esic_member": {"kind": "yes_no",
                        "text": "Are you a member of EPF, ESIC or NPS through your job?"},
    "wants_business": {"kind": "yes_no",
                       "text": "Are you planning to start a new business or expand an existing one?"},
    "preparing_for_exams": {"kind": "yes_no",
                            "text": "Are you preparing for competitive exams like UPSC, state PSC, "
                                    "SSC, JEE or NEET?"},
    "marriage_planned": {"kind": "yes_no",
                         "text": "Is a marriage planned in the coming months?"},

    # ---- house, land and gas
    "has_pucca_house": {"kind": "yes_no",
                        "text": "Does your family own a pucca (brick and concrete) house anywhere in India?"},
    "owns_house": {"kind": "yes_no",
                   "text": "Is the house you live in owned in your own name?"},
    "owns_farmland": {"kind": "yes_no", "text": "Do you own farmland in your name?"},
    "land_acres": {"kind": "number", "min": 0.0, "max": 1000.0, "step": 0.5, "unit": "acres",
                   "text": "How many acres of farmland do you own?",
                   "help": "1 hectare = 2.47 acres."},
    "has_lpg_connection": {"kind": "yes_no",
                           "text": "Does your household already have an LPG gas connection?"},

    # ---- education details
    "final_year_student": {"kind": "yes_no", "text": "Are you in the final year of your course?"},
    "technical_course": {"kind": "yes_no",
                         "text": "Is your course an AICTE-approved technical course "
                                 "(engineering, pharmacy, architecture, etc.)?"},
    "class12_top20_percentile": {"kind": "yes_no",
                                 "text": "Were your Class 12 marks in the top 20% of students in "
                                         "your board?",
                                 "help": "Your board publishes the cut-off marks for this every year."},
    "nmms_cleared": {"kind": "yes_no",
                     "text": "Did you clear the NMMS (National Means-cum-Merit) scholarship exam in Class 8?"},
    "quality_institution": {"kind": "yes_no",
                            "text": "Is your college on the government's list of top institutions "
                                    "(e.g. IIT, IIM, NIT, AIIMS, or NIRF-ranked)?"},
    "admitted_abroad": {"kind": "yes_no",
                        "text": "Do you have an admission offer from a university abroad?"},

    # ---- official lists (the user may need to look these up)
    "on_pmjay_list": {"kind": "yes_no",
                      "text": "Is your family's name on the Ayushman Bharat (PM-JAY) list?",
                      "help": "Check at beneficiary.nha.gov.in with your Aadhaar or ration card number.",
                      "link": "https://beneficiary.nha.gov.in"},
    "on_awaas_list": {"kind": "yes_no",
                      "text": "Is your family's name on the PM Awas Yojana – Gramin list?",
                      "help": "Ask your gram panchayat or search on pmayg.nic.in.",
                      "link": "https://pmayg.nic.in"},
}

# When two questions settle the same number of schemes, ask the easier one first.
ASK_ORDER = [
    "marital_status", "study_level", "bpl_card", "income_tax_payer", "owns_farmland", "land_acres",
    "has_pucca_house", "owns_house", "has_lpg_connection", "govt_employee_in_family",
    "epf_esic_member", "wants_business", "preparing_for_exams", "is_minority",
    "disability_percent", "is_pregnant_or_lactating", "marriage_planned", "years_in_state",
    "children_in_family", "final_year_student", "technical_course", "nmms_cleared",
    "class12_top20_percentile", "quality_institution", "admitted_abroad",
    "on_pmjay_list", "on_awaas_list",
]
assert set(ASK_ORDER) == set(QUESTIONS), set(ASK_ORDER) ^ set(QUESTIONS)
