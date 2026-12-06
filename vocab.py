"""Allowed values for profile fields. Shared by the app, the data validator and tests.

Scheme rules in data/schemes.json may only use these exact strings.
"""

STATES = ["Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Delhi",
          "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala",
          "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland",
          "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
          "Uttar Pradesh", "Uttarakhand", "West Bengal", "Other UT / State"]

NORTH_EAST = ["Arunachal Pradesh", "Assam", "Manipur", "Meghalaya", "Mizoram", "Nagaland",
              "Sikkim", "Tripura"]

AREAS = ["Rural", "Urban"]
CATEGORIES = ["General", "OBC", "SC", "ST", "EWS"]
GENDERS = ["Male", "Female", "Other"]   # "Other" = transgender / third gender

OCCUPATIONS = [
    "Farmer",
    "Agricultural Labourer",
    "Fisher",
    "Student",
    "Street Vendor",
    "Artisan / Craftsperson",
    "Self-employed / Small Business",
    "Construction Worker",
    "Domestic / Unorganised Worker",
    "Salaried (Private)",
    "Government Employee",
    "Unemployed / Job Seeker",
    "Homemaker",
    "Retired",
    "Other",
]

UNORGANISED_WORK = ["Agricultural Labourer", "Fisher", "Street Vendor", "Artisan / Craftsperson",
                    "Construction Worker", "Domestic / Unorganised Worker"]

MARITAL_STATUSES = ["Unmarried", "Married", "Widowed", "Divorced / Separated"]

STUDY_LEVELS = ["Not studying", "Class 1-8", "Class 9-10", "Class 11-12", "Diploma / ITI",
                "Undergraduate", "Postgraduate", "PhD"]
PRE_MATRIC = ["Class 9-10"]
POST_MATRIC = ["Class 11-12", "Diploma / ITI", "Undergraduate", "Postgraduate", "PhD"]
HIGHER_ED = ["Diploma / ITI", "Undergraduate", "Postgraduate", "PhD"]

BOOLEAN_FIELDS = ["bpl_card", "owns_farmland", "has_pucca_house", "owns_house", "is_minority",
                  "income_tax_payer", "govt_employee_in_family", "is_pregnant_or_lactating",
                  "epf_esic_member", "wants_business", "preparing_for_exams",
                  # asked only as follow-up questions, when they decide a scheme
                  "has_lpg_connection", "marriage_planned", "final_year_student",
                  "technical_course", "class12_top20_percentile", "nmms_cleared",
                  "quality_institution", "admitted_abroad", "on_pmjay_list", "on_awaas_list"]

NUMERIC_FIELDS = ["age", "income", "disability_percent", "land_acres", "years_in_state",
                  "children_in_family"]

# The short form. Everything else is asked only if it decides a scheme.
CORE_FIELDS = ["age", "gender", "state", "area", "category", "occupation", "income",
               "marital_status", "study_level"]

# Janani Suraksha Yojana "low performing states": every pregnant woman qualifies there.
JSY_LPS_STATES = ["Uttar Pradesh", "Uttarakhand", "Bihar", "Jharkhand", "Madhya Pradesh",
                  "Chhattisgarh", "Assam", "Rajasthan", "Odisha"]

LANGUAGES = ["English", "Hindi", "Bengali", "Tamil", "Telugu", "Marathi", "Gujarati",
             "Kannada", "Malayalam", "Punjabi"]

# Which rule key is checked against which vocabulary
LIST_RULE_VOCAB = {
    "genders": GENDERS,
    "states": STATES,
    "areas": AREAS,
    "categories": CATEGORIES,
    "occupations": OCCUPATIONS,
    "exclude_occupations": OCCUPATIONS,
    "marital_statuses": MARITAL_STATUSES,
    "study_levels": STUDY_LEVELS,
}
