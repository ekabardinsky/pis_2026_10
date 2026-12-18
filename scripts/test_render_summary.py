import unittest
from zoneinfo import ZoneInfo

from render_summary import render_summary


class SummaryTests(unittest.TestCase):
    def render(self, grades):
        groups = [{"id": "group01", "name": "Команда | тест"}]
        labs = [{"id": f"lab{i:02}", "title": f"Работа {i}", "required": True,
                 "deadline": "2026-10-30T23:59:59+05:00"} for i in range(1, 7)]
        results = [{"lab_id": lab["id"], "grade": grade,
                    "status": "checked" if grade is not None else "not_submitted",
                    "review": {"major_errors": ["Ошибка"], "minor_comments": []}}
                   for lab, grade in zip(labs, grades)]
        return render_summary(groups, labs, {"groups": [{"id": "group01", "labs": results}]},
                              ZoneInfo("Asia/Yekaterinburg"))

    def test_complete_average_rounds_down(self):
        text = self.render([5, 5, 4, 5, 4, 5])
        self.assertIn("| Команда &#124; тест | 4 | 4.67 | 6/6 |", text)
        self.assertIn("5<br>[Открыть отчёт и замечания](results/group01/lab01.md)", text)
        self.assertIn("30.10.2026 23:59", text)
        self.assertIn("lab01 — исправить: 1", text)

    def test_application_caps_automatic_grade(self):
        self.assertIn("| Команда &#124; тест | 3 | 4.67 | 6/6 |", self.render([5] * 5 + [3]))

    def test_application_below_three_blocks_automatic_grade(self):
        for grade in (0, 1, 2):
            with self.subTest(grade=grade):
                self.assertIn("| Команда &#124; тест | — |", self.render([5] * 5 + [grade]))

    def test_incomplete_has_current_average_only(self):
        for grades in ([5] * 5 + [None], [None] + [5] * 5):
            with self.subTest(grades=grades):
                self.assertIn("| Команда &#124; тест | — | 5.00 | 5/6 |", self.render(grades))

    def test_no_grades(self):
        self.assertIn("| Команда &#124; тест | — | — | 0/6 |", self.render([None] * 6))


if __name__ == "__main__":
    unittest.main()
