# Copyright (c) 2025, Sahl and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class CompanyProfile(Document):
    def on_update(self):
        self.sync_customer()

    def sync_customer(self):
        customer_id = self.erpnext_customer or frappe.db.get_value(
            "Customer", {"customer_name": self.company_name, "customer_type": "Company"}, "name"
        )
        if customer_id:
            customer = frappe.get_doc("Customer", customer_id)
        else:
            customer = frappe.new_doc("Customer")
            customer.customer_name = self.company_name
            customer.customer_type = "Company"
            selling = frappe.get_single("Selling Settings")
            for fieldname, doctype in (("customer_group", "Customer Group"), ("territory", "Territory")):
                customer.set(
                    fieldname,
                    selling.get(fieldname)
                    or frappe.db.get_value(doctype, {"is_group": 0}, "name", order_by="name asc"),
                )

        # The hotel Customer validation derives its display name from these fields.
        if not (customer.custom_first_name or customer.custom_last_name):
            customer.custom_first_name = customer.customer_name

        customer.payment_terms = self.payment_terms or None
        company = frappe.db.get_single_value("Hotel Settings", "hotel_company") or (
            frappe.defaults.get_global_default("company")
        )
        if company:
            limit = next((row for row in customer.credit_limits if row.company == company), None)
            if limit:
                limit.credit_limit = flt(self.credit_limit)
            elif flt(self.credit_limit):
                customer.append("credit_limits", {"company": company, "credit_limit": self.credit_limit})
        elif flt(self.credit_limit):
            frappe.throw(_("Set the hotel company before assigning a credit limit."))

        customer.tax_id = self.tax_id or None
        customer.tax_category = self.tax_category or None
        customer.tax_withholding_category = self.tax_withholding_category or None

        address_ids = [
            row.link_name for row in self.addresses if row.link_doctype == "Address" and row.link_name
        ]
        if address_ids and not customer.customer_primary_address:
            customer.customer_primary_address = address_ids[0]
        customer.save(ignore_permissions=True)

        for name in dict.fromkeys(address_ids):
            address = frappe.get_doc("Address", name)
            if not any(
                row.link_doctype == "Customer" and row.link_name == customer.name for row in address.links
            ):
                address.append("links", {"link_doctype": "Customer", "link_name": customer.name})
                address.save(ignore_permissions=True)

        if self.erpnext_customer != customer.name:
            self.db_set("erpnext_customer", customer.name, update_modified=False)
