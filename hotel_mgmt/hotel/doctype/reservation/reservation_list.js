// Copyright (c) 2025, Sahl and contributors
// For license information, please see license.txt

frappe.listview_settings.Reservation = {
    async onload(list) {
        const { message: available } = await frappe.call({
            method: "hotel_mgmt.demo_data.channel_booking.is_available",
            type: "GET",
        });
        if (!available) return;

        list.page.add_inner_button(__("Channel Booking Demo"), () => {
            const method = "hotel_mgmt.demo_data.channel_booking.apply_event";
            const dialog = new frappe.ui.Dialog({
                title: __("Booking.com (Demo)"),
                fields: [
                    {
                        fieldname: "action",
                        label: __("Action"),
                        fieldtype: "Select",
                        options: ["Create", "Modify", "Cancel"],
                        default: "Create",
                        reqd: 1,
                    },
                    {
                        fieldname: "reference",
                        label: __("External Booking Reference"),
                        fieldtype: "Data",
                        default: `DEMO-${Date.now()}`,
                        reqd: 1,
                    },
                    {
                        fieldname: "check_in",
                        label: __("Check in Date"),
                        fieldtype: "Date",
                        default: frappe.datetime.add_days(frappe.datetime.get_today(), 30),
                        depends_on: "eval:doc.action !== 'Cancel'",
                        mandatory_depends_on: "eval:doc.action !== 'Cancel'",
                    },
                    {
                        fieldname: "check_out",
                        label: __("Check out Date"),
                        fieldtype: "Date",
                        default: frappe.datetime.add_days(frappe.datetime.get_today(), 32),
                        depends_on: "eval:doc.action !== 'Cancel'",
                        mandatory_depends_on: "eval:doc.action !== 'Cancel'",
                    },
                ],
                primary_action_label: __("Simulate Event"),
                async primary_action(values) {
                    const { message } = await frappe.call({
                        method,
                        type: "POST",
                        args: values,
                        freeze: true,
                    });
                    dialog.hide();
                    frappe.set_route("Form", "Reservation", message.reservation);
                },
            });
            dialog.show();
        });
    },
};
