# Copyright (c) 2025, Sahl and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class HotelSettings(Document):
    def validate(self):
        if self.default_room_item:
            item = frappe.get_cached_doc("Item", self.default_room_item)
            if item.is_stock_item or not item.is_sales_item or item.disabled:
                frappe.throw(_("Select an enabled, non-stock sales item for room nights."))
        if self.hotel_warehouse and self.hotel_company:
            warehouse_company = frappe.get_cached_value("Warehouse", self.hotel_warehouse, "company")
            if warehouse_company != self.hotel_company:
                frappe.throw(_("The hotel warehouse must belong to the hotel company."))
