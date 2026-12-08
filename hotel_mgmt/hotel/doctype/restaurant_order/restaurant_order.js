// Copyright (c) 2025, Sahl and contributors
// For license information, please see license.txt

function active_restaurant_stay_filters(room) {
    const today = frappe.datetime.get_today();
    return {
        room,
        docstatus: 1,
        status: ["in", ["Checked-in", "Checked In", "Check in"]],
        check_in_date: ["<=", today],
        check_out_date: [">=", today],
    };
}

frappe.ui.form.on("Restaurant Order", {
    setup(frm) {
        // The server removes this order's charge rows when the order is cancelled.
        frm.ignore_doctypes_on_cancel_all = [
            ...new Set([...(frm.ignore_doctypes_on_cancel_all || []), "Reservation"]),
        ];
        frm.set_query("reservation", () => ({
            filters: active_restaurant_stay_filters(frm.doc.room || ""),
        }));
        frm.set_query("item_code", "items", () => ({
            filters: { disabled: 0, is_sales_item: 1, is_stock_item: 0 },
        }));
    },

    async room(frm) {
        const room = frm.doc.room;
        await frm.set_value({ reservation: "", guest_name: "" });
        if (!room) return;

        const stays = await frappe.db.get_list("Reservation", {
            fields: ["name"],
            filters: active_restaurant_stay_filters(room),
            limit: 2,
        });
        if (frm.doc.room === room && !frm.doc.reservation && stays.length === 1) {
            await frm.set_value("reservation", stays[0].name);
        }
    },

    async reservation(frm) {
        const name = frm.doc.reservation;
        if (!name) return;

        const { message } = await frappe.db.get_value("Reservation", name, [
            "primary_guest",
            "guest_profile",
            "customer",
        ]);
        if (message && frm.doc.reservation === name) {
            await frm.set_value(
                "guest_name",
                message.primary_guest || message.guest_profile || message.customer
            );
        }
    },
});
