# Copyright (c) 2025, Sahl and Contributors
# See license.txt

from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, getdate, nowdate

from hotel_mgmt.demo_data.channel_booking import SOURCE, _apply_event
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


class TestChannelBookingDemo(FrappeTestCase):
    def test_create_replay_reschedule_and_cancel(self):
        suffix = frappe.generate_hash(length=8).upper()
        room_type = frappe.get_doc(
            {
                "doctype": "Room Type",
                "base_rate": 120,
                "room_type_name": "Single Room",
                "description": f"Channel QA {suffix}",
            }
        ).insert()
        room = frappe.get_doc(
            {
                "doctype": "Room",
                "building": "A",
                "floor": "1",
                "room_number": f"QA-CHANNEL-{suffix}",
                "room_type": room_type.name,
            }
        ).insert()
        reference = f"DEMO-{suffix}"
        today = getdate(nowdate())
        arrival, departure, moved_arrival, moved_departure = (
            getdate(add_days(today, offset)) for offset in (10, 12, 15, 18)
        )

        stay = _apply_event("Create", reference, arrival, departure, room=room.name)
        self.assertEqual(reservation.reservation_status(stay), "Confirmed")
        self.assertEqual(stay.booking_source, SOURCE)
        self.assertEqual(stay.external_booking_reference, reference)
        self.assertEqual(stay.total_amount, 240)
        self.assertTrue(reservation.occupied_periods([room.name], arrival, departure))
        replay = _apply_event("Create", reference, arrival, departure)
        self.assertEqual(replay.name, stay.name)
        self.assertEqual(frappe.db.count("Reservation", {"external_booking_reference": reference}), 1)

        moved = _apply_event("Modify", reference, moved_arrival, moved_departure)
        self.assertEqual(moved.name, stay.name)
        self.assertEqual(getdate(moved.check_in_date), moved_arrival)
        self.assertEqual(moved.nights, 3)
        self.assertEqual(moved.total_amount, 360)
        self.assertFalse(reservation.occupied_periods([room.name], arrival, departure))
        self.assertTrue(reservation.occupied_periods([room.name], moved_arrival, moved_departure))

        cancelled = _apply_event("Cancel", reference, None, None)
        self.assertEqual(cancelled.docstatus, 2)
        self.assertEqual(reservation.reservation_status(cancelled), "Cancelled")
        self.assertFalse(reservation.occupied_periods([room.name], moved_arrival, moved_departure))
        self.assertEqual(_apply_event("Cancel", reference, None, None).name, stay.name)
