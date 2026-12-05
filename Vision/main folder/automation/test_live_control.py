import unittest
from unittest.mock import patch
from types import SimpleNamespace

from automation import live_control


class LiveUtilityCommandTests(unittest.TestCase):
    def test_calculates_spoken_arithmetic(self):
        response = live_control.handle_utility_command("calculate 25 times 4 plus 10")
        self.assertEqual(response, {"reply": "Calculation result: 110"})

    def test_calculates_parentheses_and_exponents(self):
        response = live_control.handle_utility_command("compute (2 + 3) ^ 4")
        self.assertEqual(response, {"reply": "Calculation result: 625"})

    def test_rejects_code_in_calculation(self):
        response = live_control.handle_utility_command(
            "calculate __import__('os').system('whoami')"
        )
        self.assertIn("basic arithmetic operators only", response["reply"])

    def test_reports_division_by_zero(self):
        response = live_control.handle_utility_command("calculate 10 / 0")
        self.assertIn("not dividing by zero", response["reply"])

    def test_rejects_complex_results(self):
        response = live_control.handle_utility_command("calculate (-1) ^ 0.5")
        self.assertIn("real-number results", response["reply"])

    def test_does_not_consume_general_what_is_questions(self):
        self.assertIsNone(live_control.handle_utility_command("what is machine learning"))

    def test_does_not_treat_url_paths_as_spoken_arithmetic(self):
        self.assertIsNone(
            live_control.handle_utility_command(
                "Please learn this: https://youtu.be/dQw4w9WgXcQ"
            )
        )

    def test_live_command_uses_the_same_utility_handler(self):
        response = live_control.handle_live_command("calculate 25 times 4 plus 10")
        self.assertEqual(response, {"reply": "Calculation result: 110"})

    def test_reports_system_status_with_optional_battery(self):
        memory = SimpleNamespace(percent=50, available=2 * 1024**3)
        disk = SimpleNamespace(percent=70, free=10 * 1024**3)
        with (
            patch.object(live_control.psutil, "virtual_memory", return_value=memory),
            patch.object(live_control.psutil, "disk_usage", return_value=disk),
            patch.object(live_control.psutil, "cpu_percent", return_value=12),
            patch.object(live_control.psutil, "sensors_battery", return_value=None),
        ):
            response = live_control.handle_utility_command("system status")
        self.assertIn("CPU usage: 12%", response["reply"])
        self.assertIn("Memory usage: 50%", response["reply"])
        self.assertIn("Disk usage: 70%", response["reply"])
        self.assertNotIn("Battery:", response["reply"])

    def test_reports_battery_unavailability(self):
        with patch.object(live_control.psutil, "sensors_battery", return_value=None):
            response = live_control.handle_utility_command("battery status")
        self.assertEqual(response, {"reply": "Is device par battery status available nahi hai."})

    def test_reports_local_date(self):
        with patch.object(live_control, "datetime") as mock_datetime:
            mock_datetime.now.return_value.strftime.return_value = "Aaj Sunday, 01 November 2026 hai."
            response = live_control.handle_utility_command("today date")
        self.assertEqual(response, {"reply": "Aaj Sunday, 01 November 2026 hai."})


if __name__ == "__main__":
    unittest.main()
