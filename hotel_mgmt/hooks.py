# -------------------------------------------------------------------
# Hotel Management App - hooks.py
# Last Updated: 2025-09-28 04:45 PM
# Author: Sahl (info@sahl-tech.com)
# -------------------------------------------------------------------

# Basic app info
app_name = "hotel_mgmt"
app_title = "Hotel Management"
app_publisher = "Sahl"
app_description = "Hotel management system"
app_email = "info@sahl-tech.com"
app_license = "mit"

required_apps = ["erpnext"]

# Operational records and workspaces are not imported as fixtures.
fixtures = [
    "Custom Field",
    "Property Setter",
    "Workflow",
    "Client Script",
]

before_install = "hotel_mgmt.setup.ensure_workflow_dependencies"
before_migrate = "hotel_mgmt.setup.ensure_workflow_dependencies"
after_migrate = "hotel_mgmt.setup.migrate_reservations"

# Doc Events (Reservation & Housekeeping use controller methods directly)
doc_events = {
    "Customer": {
        "validate": "hotel_mgmt.custom.customer.set_customer_name",
    },
}

# Scheduler Events
scheduler_events = {
    "daily": ["hotel_mgmt.api.release_allotments", "hotel_mgmt.api.expire_hotel_contracts"],
}

# Include JS & CSS
app_include_js = ["/assets/hotel_mgmt/js/guest_profile.js", "/assets/hotel_mgmt/js/hotel.js"]

app_include_css = [
    "/assets/hotel_mgmt/css/dashboard.css",
    "/assets/hotel_mgmt/css/availability.css",
]

# Doctype JS (custom listview indicators)
doctype_js = {"Room": "public/js/room_indicator.js"}

page_js = {"point-of-sale": "public/js/restaurant_pos.js"}
