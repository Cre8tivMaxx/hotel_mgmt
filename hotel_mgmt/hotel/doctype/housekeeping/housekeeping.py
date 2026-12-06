# Copyright (c) 2025, Sahl and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from hotel_mgmt.availability import has_in_house_guest, room_is_blocked
from hotel_mgmt.utils import set_room_fields


class Housekeeping(Document):
    def on_submit(self):
        if not self.room_number or not self.return_status:
            frappe.throw(_("Select the room and its condition after cleaning."))

        room = frappe.db.get_value(
            "Room",
            self.room_number,
            ["active", "status", "clean_status", "out_of_order", "out_of_service"],
            as_dict=True,
            for_update=True,
        )
        fields = {"clean_status": self.return_status, "last_housekeeping_update": now_datetime()}
        if not room_is_blocked(room):
            fields["status"] = (
                "Occupied" if has_in_house_guest(self.room_number, for_update=True) else "Available"
            )
        set_room_fields(self.room_number, fields)
