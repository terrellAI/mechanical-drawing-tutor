"""Acceptance checks must reject plausible wrong restricted exports."""
import unittest

from verify_installation import verify_restricted_payload


class RestrictedAcceptanceTests(unittest.TestCase):
    def payload(self, mode="construction"):
        return {"mode": mode, "scene": {"elements": [{"layer": "given"}]},
                "timeline": {"actions": [{"disclosure": "given"}]},
                "steps": [{"disclosure": "given", "description": "查看已知轮廓"}]}

    def test_shared_property_name_is_not_attached_model_data(self):
        verify_restricted_payload(self.payload(), "if (model.step_attachment) {}", "construction", "ACTUAL_STEP_BYTES")

    def test_hidden_solution_explanation_is_rejected(self):
        payload = self.payload()
        payload["steps"].append({"disclosure": "solution", "description": "完整答案"})
        with self.assertRaisesRegex(ValueError, "step explanations"):
            verify_restricted_payload(payload, "", "construction", "ACTUAL_STEP_BYTES")

    def test_construction_cannot_pass_as_exercise(self):
        with self.assertRaisesRegex(ValueError, "wrong export mode"):
            verify_restricted_payload(self.payload(), "", "exercise", "ACTUAL_STEP_BYTES")
        for section, field, value in [("scene", "elements", {"layer": "construction"}),
                                      ("timeline", "actions", {"disclosure": "construction"})]:
            payload = self.payload("exercise")
            payload[section][field].append(value)
            with self.subTest(section=section), self.assertRaises(ValueError):
                verify_restricted_payload(payload, "", "exercise", "ACTUAL_STEP_BYTES")

    def test_nested_attachment_and_actual_bytes_are_rejected(self):
        payload = self.payload()
        payload["extra"] = {"step_attachment": {"base64": "ACTUAL_STEP_BYTES"}}
        with self.assertRaisesRegex(ValueError, "model/STEP"):
            verify_restricted_payload(payload, "", "construction", "ACTUAL_STEP_BYTES")
        with self.assertRaisesRegex(ValueError, "model/STEP"):
            verify_restricted_payload(self.payload(), "ACTUAL_STEP_BYTES", "construction", "ACTUAL_STEP_BYTES")


if __name__ == "__main__":
    unittest.main()
