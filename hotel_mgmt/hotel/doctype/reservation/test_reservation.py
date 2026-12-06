# Copyright (c) 2025, Sahl and Contributors
# See license.txt

from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from hotel_mgmt.hotel.doctype.reservation import reservation


class TestReservation(FrappeTestCase):
    def setUp(self):
        self.stay = SimpleNamespace(
            room="Test Room",
            name="Test Reservation",
            status="Confirmed",
            primary_guest="Test Guest",
            check_in_date=date(2026, 12, 6),
            check_out_date=date(2026, 12, 7),
        )
        self.room = SimpleNamespace(
            active=1, status="Available", clean_status="Clean", out_of_order=0, out_of_service=0
        )

    def test_maintenance_flags_prevent_confirmation(self):
        for flag in ("out_of_service", "out_of_order"):
            with (
                self.subTest(flag=flag),
                patch.object(self.room, flag, 1),
                patch.object(frappe.db, "get_value", return_value=self.room),
            ):
                with self.assertRaisesRegex(frappe.ValidationError, "out of service"):
                    reservation.Reservation._validate_room(self.stay)

    def test_overlapping_reservation_prevents_confirmation(self):
        with (
            patch.object(frappe.db, "get_value", return_value=self.room),
            patch.object(reservation, "occupied_periods", return_value=["Existing Stay"]) as conflicts,
        ):
            with self.assertRaisesRegex(frappe.ValidationError, "already has a reservation"):
                reservation.Reservation._validate_room(self.stay)

        conflicts.assert_called_once_with(
            [self.stay.room],
            self.stay.check_in_date,
            self.stay.check_out_date,
            self.stay.name,
            for_update=True,
        )

    def test_clean_vacant_room_can_be_checked_in_during_stay(self):
        self.stay.status = "Checked-in"
        with (
            patch.object(frappe.db, "get_value", return_value=self.room),
            patch.object(reservation, "occupied_periods", return_value=[]),
            patch.object(reservation, "has_in_house_guest", return_value=False),
            patch.object(reservation, "nowdate", return_value="2026-12-06"),
        ):
            reservation.Reservation._validate_room(self.stay)

    def test_check_in_is_blocked_before_arrival_on_departure_or_while_dirty(self):
        self.stay.status = "Checked-in"
        for today, condition, message in (
            ("2026-12-05", "Clean", "during the booked stay"),
            ("2026-12-07", "Clean", "during the booked stay"),
            ("2026-12-06", "Dirty", "must be cleaned"),
        ):
            with (
                self.subTest(today=today, condition=condition),
                patch.object(self.room, "clean_status", condition),
                patch.object(frappe.db, "get_value", return_value=self.room),
                patch.object(reservation, "occupied_periods", return_value=[]),
                patch.object(reservation, "has_in_house_guest", return_value=False),
                patch.object(reservation, "nowdate", return_value=today),
            ):
                with self.assertRaisesRegex(frappe.ValidationError, message):
                    reservation.Reservation._validate_room(self.stay)
