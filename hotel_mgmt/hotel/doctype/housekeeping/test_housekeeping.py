# Copyright (c) 2025, Sahl and Contributors
# See license.txt

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from hotel_mgmt.hotel.doctype.housekeeping import housekeeping


class TestHousekeeping(FrappeTestCase):
    def test_cleaning_updates_status_without_reopening_a_blocked_room(self):
        now = datetime(2026, 12, 6, 12)
        job = SimpleNamespace(room_number="Test Room", return_status="Clean")

        for blocked, occupied, expected in (
            (False, False, "Available"),
            (False, True, "Occupied"),
            (True, False, None),
        ):
            room = SimpleNamespace(
                active=1, status="Dirty", clean_status="Dirty", out_of_order=0, out_of_service=int(blocked)
            )
            with (
                self.subTest(blocked=blocked, occupied=occupied),
                patch.object(frappe.db, "get_value", return_value=room),
                patch.object(housekeeping, "has_in_house_guest", return_value=occupied),
                patch.object(housekeeping, "now_datetime", return_value=now),
                patch.object(housekeeping, "set_room_fields") as update,
            ):
                housekeeping.Housekeeping.on_submit(job)
                fields = {"clean_status": "Clean", "last_housekeeping_update": now}
                if expected:
                    fields["status"] = expected
                update.assert_called_once_with(job.room_number, fields)
