# Copyright (c) 2025, Sahl and Contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase


class TestCompanyProfile(FrappeTestCase):
    def test_customer_created_from_company_profile(self):
        company = frappe.defaults.get_global_default("company")
        self.assertTrue(company, "Set a default company for the test site")
        frappe.db.set_single_value("Hotel Settings", "hotel_company", company)

        profile_name = f"Hotel Test Company {frappe.generate_hash(length=8)}"
        terms = frappe.get_doc(
            {
                "doctype": "Payment Terms Template",
                "template_name": f"{profile_name} 30 Days",
                "terms": [
                    {
                        "invoice_portion": 100,
                        "due_date_based_on": "Day(s) after invoice date",
                        "credit_days": 30,
                    }
                ],
            }
        ).insert()
        address = frappe.get_doc(
            {
                "doctype": "Address",
                "address_title": profile_name,
                "address_type": "Billing",
                "address_line1": "Test Street",
                "city": "Riyadh",
                "country": "Saudi Arabia",
            }
        ).insert()
        profile = frappe.get_doc(
            {
                "doctype": "Company Profile",
                "company_name": profile_name,
                "company_type": "Corporate",
                "credit_limit": 5000,
                "payment_terms": terms.name,
                "addresses": [{"link_doctype": "Address", "link_name": address.name}],
            }
        ).insert()

        profile.reload()
        self.assertTrue(profile.erpnext_customer, "Customer was not linked back")
        customer = frappe.get_doc("Customer", profile.erpnext_customer)
        self.assertEqual(customer.customer_name, profile_name)
        self.assertEqual(customer.payment_terms, terms.name)
        self.assertEqual(customer.customer_primary_address, address.name)
        self.assertIn((company, 5000), [(row.company, row.credit_limit) for row in customer.credit_limits])
        self.assertIn(
            ("Customer", customer.name),
            [(row.link_doctype, row.link_name) for row in address.reload().links],
        )

        profile.credit_limit = 6000
        profile.save()
        self.assertEqual(profile.reload().erpnext_customer, customer.name)
        self.assertEqual(frappe.db.count("Customer", {"customer_name": profile_name}), 1)
        limits = [row.credit_limit for row in customer.reload().credit_limits if row.company == company]
        self.assertEqual(limits, [6000])
