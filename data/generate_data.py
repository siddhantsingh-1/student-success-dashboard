#!/usr/bin/env python3
"""
Synthetic data generator for the Student Success & Retention Dashboard.

IMPORTANT: Every record produced by this script is entirely fabricated.
No real student, institution, or educational record was used as a source.
This exists purely to give the dashboard realistic *structure* to surface
(rather than pure noise) for demonstration purposes.

Design notes
------------
- A fixed RNG seed (SEED) makes the output byte-for-byte reproducible.
- We simulate a *panel*: each synthetic student enters in one term (their
  "entry cohort") and appears as one row per term they persist, ending
  when they fail to retain into the next term or the observation window
  (6 terms) closes. This is why total rows land "around" 4,000 rather than
  exactly some round number tied to a student count -- it falls out of the
  survival process, just like a real registrar extract would.
- Retention is generated from a logistic model per term-record so the
  *dashboard's headline claims are true by construction*:
    * advising appointments  -> positive effect on retention
    * tutoring hours         -> positive effect on retention
    * midterm alerts         -> negative effect on retention
  Each of these coefficients is deliberately set *differently by program
  area* so the program-area breakdown chart has a real story to tell
  (e.g. advising matters more for Undeclared students; tutoring matters
  more in STEM), not just different baseline rates.
- A persistent per-student random effect (`persona_shift`) creates
  realistic within-student correlation across terms (some students are
  just more/less likely to persist, independent of any single term's
  behavior), rather than every term being an independent coin flip.
"""

import json
import math
from pathlib import Path

import numpy as np

SEED = 42
OUT_PATH = Path(__file__).parent / "cohorts.json"

TERMS = [
    "Fall 2022",
    "Spring 2023",
    "Fall 2023",
    "Spring 2024",
    "Fall 2024",
    "Spring 2025",
]

PROGRAM_AREAS = [
    "STEM",
    "Business",
    "Health Sciences",
    "Humanities & Social Sciences",
    "Undeclared / Exploratory",
]

# Roughly how many *new* students enter in each cohort term. The program
# scales slightly over time (a growing support office), and the last term
# has no room to show a "next term" outcome the way earlier terms do, but
# we still let students enter there for cross-sectional completeness.
COHORT_ENTRY_SIZES = [265, 270, 285, 295, 305, 210]

# Program-area mix at time of entry (sums to 1 per row).
PROGRAM_MIX = {
    "STEM": 0.26,
    "Business": 0.22,
    "Health Sciences": 0.18,
    "Humanities & Social Sciences": 0.20,
    "Undeclared / Exploratory": 0.14,
}

FIRST_GEN_RATE = 0.34

# --- Retention model parameters -------------------------------------------
# Each program area gets its own baseline log-odds of retention plus its own
# sensitivity (coefficient) to advising, tutoring, and alerts. This is what
# gives Chart 3 (program-area comparison) and Chart 2 (advising vs.
# retention) genuine, differentiated signal instead of uniform noise.
PROGRAM_PARAMS = {
    # name:                    base,  advising_coef, tutoring_coef, alert_coef
    "STEM": dict(base=1.45, advising=0.16, tutoring=0.11, alert=-0.62),
    "Business": dict(base=1.65, advising=0.24, tutoring=0.05, alert=-0.40),
    "Health Sciences": dict(base=1.95, advising=0.10, tutoring=0.06, alert=-0.35),
    "Humanities & Social Sciences": dict(base=1.50, advising=0.18, tutoring=0.07, alert=-0.45),
    "Undeclared / Exploratory": dict(base=1.00, advising=0.30, tutoring=0.08, alert=-0.55),
}

GPA_COEF = 0.30          # higher term GPA -> modestly higher retention log-odds
FIRST_GEN_COEF = -0.18   # small structural headwind, independent of program
CREDIT_PENALTY = 0.05    # penalty per credit away from a 15-credit full load
PERSONA_SD = 0.45        # spread of the persistent per-student random effect
NOISE_SD = 0.35          # per-term idiosyncratic noise


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def make_student_id(n):
    return f"S{n:05d}"


def main():
    rng = np.random.default_rng(SEED)

    records = []
    student_counter = 0

    program_names = list(PROGRAM_MIX.keys())
    program_probs = list(PROGRAM_MIX.values())

    for cohort_idx, cohort_term in enumerate(TERMS):
        n_entering = COHORT_ENTRY_SIZES[cohort_idx]

        programs = rng.choice(program_names, size=n_entering, p=program_probs)
        first_gen_flags = rng.random(n_entering) < FIRST_GEN_RATE
        # Persistent per-student "grit"/support-network random effect.
        personas = rng.normal(0, PERSONA_SD, size=n_entering)

        for i in range(n_entering):
            student_counter += 1
            student_id = make_student_id(student_counter)
            program = programs[i]
            first_gen = bool(first_gen_flags[i])
            persona = personas[i]
            params = PROGRAM_PARAMS[program]

            term_idx = cohort_idx
            active = True
            while active and term_idx < len(TERMS):
                term = TERMS[term_idx]

                # --- term-level behavioral variables ---
                credit_load = int(np.clip(rng.normal(14.5, 2.2), 3, 19))

                # Alerts: Poisson base, nudged up for at-risk personas.
                alert_lambda = max(0.15, 0.75 - 0.35 * persona)
                midterm_alerts = int(rng.poisson(alert_lambda))
                midterm_alerts = min(midterm_alerts, 5)

                # Advising: engaged students (and those flagged) attend more,
                # first-gen students are modestly more likely to be connected
                # to advising (many offices target outreach there).
                advising_lambda = 1.1 + 0.35 * persona + 0.4 * midterm_alerts + (0.3 if first_gen else 0)
                advising_lambda = max(0.1, advising_lambda)
                advising_appointments = int(rng.poisson(advising_lambda))
                advising_appointments = min(advising_appointments, 8)

                # Tutoring hours: gamma-distributed (right-skewed: most
                # students use little, some use a lot), shifted up for
                # students who are struggling or who lean on support.
                tutoring_shape = max(0.35, 1.0 + 0.3 * persona + 0.25 * midterm_alerts)
                tutoring_hours = float(rng.gamma(shape=1.3, scale=tutoring_shape))
                tutoring_hours = round(min(tutoring_hours, 25.0), 1)

                # Term GPA: driven by persona, dinged by alerts, helped by
                # tutoring/advising engagement, plus noise. Clipped to 0-4.
                gpa = (
                    2.55
                    + 0.55 * persona
                    - 0.18 * midterm_alerts
                    + 0.02 * tutoring_hours
                    + 0.03 * advising_appointments
                    + rng.normal(0, 0.35)
                )
                term_gpa = round(float(np.clip(gpa, 0.0, 4.0)), 2)

                # --- retention logit ---
                logit = (
                    params["base"]
                    + params["advising"] * advising_appointments
                    + params["tutoring"] * (tutoring_hours / 5.0)
                    + params["alert"] * midterm_alerts
                    + GPA_COEF * (term_gpa - 2.5)
                    + FIRST_GEN_COEF * (1 if first_gen else 0)
                    - CREDIT_PENALTY * abs(credit_load - 15)
                    + persona
                    + rng.normal(0, NOISE_SD)
                )
                retain_prob = sigmoid(logit)
                retained_next_term = bool(rng.random() < retain_prob)

                # --- intervention pipeline (only meaningful once an alert fires) ---
                alert_raised = midterm_alerts > 0
                outreach_made = bool(alert_raised and rng.random() < 0.78)
                attend_base = 0.45 + 0.10 * min(advising_appointments, 3)
                appointment_attended = bool(
                    outreach_made and rng.random() < min(attend_base, 0.92)
                )

                records.append(
                    {
                        "student_id": student_id,
                        "entry_cohort": cohort_term,
                        "term": term,
                        "term_index": term_idx,
                        "program_area": program,
                        "first_gen": first_gen,
                        "credit_load": credit_load,
                        "midterm_alerts": midterm_alerts,
                        "advising_appointments": advising_appointments,
                        "tutoring_hours": tutoring_hours,
                        "term_gpa": term_gpa,
                        "alert_raised": alert_raised,
                        "outreach_made": outreach_made,
                        "appointment_attended": appointment_attended,
                        "retained_next_term": retained_next_term,
                    }
                )

                if not retained_next_term:
                    active = False
                term_idx += 1

    payload = {
        "meta": {
            "disclaimer": (
                "All data in this file is synthetically generated for demonstration "
                "purposes only. No real student records were used."
            ),
            "seed": SEED,
            "terms": TERMS,
            "program_areas": PROGRAM_AREAS,
            "record_count": len(records),
        },
        "records": records,
    }

    OUT_PATH.write_text(json.dumps(payload, indent=None, separators=(",", ":")))
    print(f"Wrote {len(records)} records to {OUT_PATH}")


if __name__ == "__main__":
    main()
