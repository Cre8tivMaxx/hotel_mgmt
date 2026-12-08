// Copyright (c) 2025, Sahl and contributors
// For license information, please see license.txt

frappe.ui.form.on("Reservation", {
    setup(frm) {
        frm.set_query("room", () => {
            const filters = { active: 1, out_of_order: 0, out_of_service: 0 };
            if (frm.doc.room_type) filters.room_type = frm.doc.room_type;
            return { filters };
        });
    },

    refresh(frm) {
        if (frm.doc.docstatus !== 1) return;

        if (!frm.doc.workflow_state && frm.doc.status === "Confirmed") {
            add_hotel_action(frm, __("Check In"), "check_in");
        }
        if (!frm.doc.workflow_state && frm.doc.status === "Checked-in") {
            add_hotel_action(frm, __("Check Out"), "check_out");
        }
        if (frm.doc.status === "Checked-in" && frappe.model.can_create("Restaurant Order")) {
            frm.add_custom_button(__("Charge to Room"), () => {
                frappe.new_doc("Restaurant Order", {
                    room: frm.doc.room,
                    reservation: frm.doc.name,
                });
            });
        }
        if (frm.doc.status === "Checked-out" && frappe.model.can_read("Sales Invoice")) {
            add_hotel_action(frm, __("Open or Create Sales Invoice"), "make_sales_invoice");
        }
    },
});

function add_hotel_action(frm, label, action) {
    frm.add_custom_button(label, async () => {
        const { message } = await frappe.call({
            method: `hotel_mgmt.api.${action}`,
            args: { reservation: frm.doc.name },
            freeze: true,
        });
        if (action === "make_sales_invoice") {
            frappe.set_route("Form", "Sales Invoice", message);
        } else {
            frm.reload_doc();
        }
    });
}
