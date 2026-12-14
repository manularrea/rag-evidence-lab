import unittest

from rag_evidence_lab.core import inspect_case


def check(answer, *evidence, threshold=0):
    refs = " ".join(f"[s{i}]" for i in range(len(evidence)))
    return inspect_case({
        "id": "synthetic",
        "answer": f"{answer} {refs}.",
        "sources": [{"id": f"s{i}", "text": text} for i, text in enumerate(evidence)],
    }, threshold=threshold)["claims"][0]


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

    def test_bounds_never_clear_converted_numeric_span(self):
        for exact, source_exact, bounded in [
            ("Coverage lasts 2 years", "Coverage lasts 24 months", (
                "less than 24 months", "more than 24 months", "no less than 24 months",
                "no more than 24 months", "at least 24 months", "at most 24 months",
                "under 24 months", "over 24 months", "a maximum of 24 months",
                "a minimum of 24 months", "within 24 months", "24 months or more",
                "24 months or fewer", "24 months (at most)",
            )),
            ("La cobertura dura 2 años", "La cobertura dura 24 meses", (
                "menos de 24 meses", "más de 24 meses", "no menos de 24 meses",
                "no más de 24 meses", "al menos 24 meses", "a lo sumo 24 meses",
                "como máximo 24 meses", "un mínimo de 24 meses", "dentro de 24 meses",
                "24 meses o menos", "24 meses o más",
            )),
        ]:
            prefix = source_exact.split("24")[0]
            self.assertEqual(check(exact, source_exact + ".", threshold=0.45)["flags"], [])
            for expression in bounded:
                with self.subTest(expression=expression):
                    evidence = prefix + expression + "."
                    claim = check(exact, evidence, threshold=0.45)
                    self.assertIn("duration_review", claim["flags"])
                    self.assertEqual(claim["unmatched_numbers"], ["2"])
                    reverse = check(prefix + expression, exact + ".", threshold=0.45)
                    self.assertIn("duration_review", reverse["flags"])
            same = check(exact, prefix + bounded[0].replace("24 months", "2 years").replace(
                "24 meses", "2 años") + ".", threshold=0.45)
            self.assertIn("duration_review", same["flags"])

    def test_equivalence_exempts_only_the_duration_literal(self):
        claim = check("Coverage lasts 2 years and includes 2 claims", "Coverage lasts 24 months.")
        self.assertIn("unmatched_number", claim["flags"])
        self.assertEqual(claim["unmatched_numbers"], ["2"])

    def test_unrelated_numbers_keep_existing_behavior(self):
        self.assertEqual(check("The balance is 2", "The balance is 3.")["flags"], ["unmatched_number"])
