import unittest

from rag_evidence_lab.core import inspect_case


def check(answer, *evidence):
    refs = " ".join(f"[s{i}]" for i in range(len(evidence)))
    return inspect_case({
        "id": "synthetic",
        "answer": f"{answer} {refs}.",
        "sources": [{"id": f"s{i}", "text": text} for i, text in enumerate(evidence)],
    }, threshold=0)["claims"][0]


class DurationTests(unittest.TestCase):
    def test_calendar_equivalence(self):
        for answer, evidence in [
            ("Coverage lasts 2 years", "Coverage lasts 24 months."),
            ("La cobertura dura 24 meses", "La cobertura dura 2 años."),
            ("The wait is 2 weeks", "The wait is 14 days."),
        ]:
            with self.subTest(answer=answer):
                claim = check(answer, evidence)
                self.assertEqual(claim["flags"], [])
                self.assertEqual(claim["unmatched_numbers"], [])

    def test_equal_digits_with_different_units_mismatch(self):
        claim = check("Coverage lasts 2 years", "Coverage lasts 2 months.")
        self.assertEqual(claim["flags"], ["duration_mismatch"])

    def test_missing_conflicting_cross_family_and_ambiguous_review(self):
        for answer, evidence in [
            ("Coverage lasts 2 years", ("The plan has 2 exclusions.",)),
            ("Coverage lasts 2 years", ("Coverage lasts 730 days.",)),
            ("Coverage lasts 2 years", ("Coverage lasts 24 months.", "Coverage lasts 2 months.")),
            ("Coverage lasts 2 years", ("Coverage lasts 2 to 3 years.",)),
            ("Coverage lasts 2 years", ("Coverage lasts 2.000 years.",)),
            ("Coverage lasts 2 years", ("Coverage lasts at least 2 years.",)),
            ("2-3 years", ("Coverage lasts 3 years.",)),
            ("Coverage lasts 2 years", ("Coverage lasts 2", "years after purchase.")),
        ]:
            with self.subTest(answer=answer, evidence=evidence):
                self.assertIn("duration_review", check(answer, *evidence)["flags"])

    def test_equivalence_exempts_only_the_duration_literal(self):
        claim = check("Coverage lasts 2 years and includes 2 claims", "Coverage lasts 24 months.")
        self.assertIn("unmatched_number", claim["flags"])
        self.assertEqual(claim["unmatched_numbers"], ["2"])

    def test_unrelated_numbers_keep_existing_behavior(self):
        self.assertEqual(check("The balance is 2", "The balance is 3.")["flags"], ["unmatched_number"])
